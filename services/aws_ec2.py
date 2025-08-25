import boto3
from services.aws_helpers import (
    list_vpcs, list_subnets_in_vpc, list_security_groups_in_vpc, 
    list_key_pairs, list_instances_in_vpc, get_latest_ami, estimate_instance_cost
)
import time
from datetime import datetime, timedelta

class AWSVMService:
    def _select_vpc(self, region, params):
        """Select a VPC - ask user if multiple VPCs exist or use specified VPC"""
        vpc_identifier = params.get("VpcId") or params.get("VpcName")
        
        if not vpc_identifier:
            # No VPC specified in command, ask user
            vpcs = list_vpcs(region)
            
            if not vpcs:
                return None, "❌ No VPCs found in this region."
            
            if len(vpcs) == 1:
                # Only one VPC, use it automatically
                vpc_id = vpcs[0]['id']
                print(f"🤖 Using VPC: {vpcs[0]['name']} ({vpc_id})")
            else:
                # Multiple VPCs, ask user to choose
                print("🤖 🌐 Available VPCs:")
                for i, vpc in enumerate(vpcs, 1):
                    default_tag = " (default)" if vpc.get('is_default') else ""
                    print(f"  {i}. {vpc['name']} ({vpc['id']}){default_tag}")
                
                vpc_input = input("👉 Select a VPC (number, name, or ID): ").strip()
                if vpc_input.isdigit():
                    vpc_id = vpcs[int(vpc_input) - 1]['id']
                else:
                    match = next((v for v in vpcs if v['name'].lower() == vpc_input.lower() 
                                 or v['id'] == vpc_input), None)
                    if not match:
                        return None, f"❌ VPC '{vpc_input}' not found."
                    vpc_id = match['id']
        else:
            # VPC specified in command, find it
            vpcs = list_vpcs(region)
            
            # First try to match by ID
            vpc_match = next((v for v in vpcs if v['id'] == vpc_identifier), None)
            
            if not vpc_match:
                # If not found by ID, try to match by name
                vpc_match = next((v for v in vpcs if v['name'].lower() == vpc_identifier.lower()), None)
            
            if not vpc_match:
                return None, f"❌ VPC '{vpc_identifier}' not found."
            
            vpc_id = vpc_match['id']
            print(f"🤖 Using VPC: {vpc_match['name']} ({vpc_id})")
        
        return vpc_id, None

    def create_vm(self, params):
        region = params.get("Region") or input("🤖 📍 Which region should I use? (e.g., us-east-1, us-west-2): ")
        instance_type = params.get("InstanceType") or input("🤖 ⚙️ Which VM size do you want? (e.g., t3.micro, m5.large): ")
        os_choice = params.get("OS") or input("🤖 💿 Which operating system would you like? (Amazon Linux / Ubuntu / Windows): ")
        
        # --- Number of instances (from params or default to 1) ---
        instance_count = 1  # Default value
        if "count" in params:
            try:
                count = int(params["count"])
                if 1 <= count <= 20:  # AWS limit is 20 per request
                    instance_count = count
                else:
                    print("⚠️ Invalid count. Using default of 1 instance.")
            except (ValueError, TypeError):
                print("⚠️ Invalid count format. Using default of 1 instance.")
        
        # --- Select VPC ---
        vpc_id, error = self._select_vpc(region, params)
        if error:
            return error
        
        # --- Subnets ---
        subnets = list_subnets_in_vpc(region, vpc_id)
        if not subnets:
            return f"❌ No subnets found in VPC {vpc_id}."
        
        print("🤖 🌐 Available Subnets:")
        for i, s in enumerate(subnets, 1):
            type_tag = " (Public)" if s.get('is_public') else " (Private)"
            print(f"  {i}. {s['name']} ({s['id']}){type_tag} in {s['az']}")
        
        subnet_input = input("👉 Select a subnet (number, name, or ID): ").strip()
        if subnet_input.isdigit():
            subnet_info = subnets[int(subnet_input) - 1]
        else:
            match = next((s for s in subnets if s["name"].lower() == subnet_input.lower()
                         or s["id"] == subnet_input), None)
            if not match:
                return f"❌ Subnet '{subnet_input}' not found."
            subnet_info = match
        
        subnet_id = subnet_info["id"]
        
        # --- Check if subnet is public or private ---
        is_public_subnet = subnet_info.get('is_public', False)
        
        # --- Ask about public IP assignment ---
        if is_public_subnet:
            assign_public_ip = input("🤖 🌐 Do you want to assign a public IP? (yes/no): ").strip().lower() == "yes"
            associate_public_ip = assign_public_ip
        else:
            print("🤖 🌐 Private subnet detected - no public IP will be assigned")
            associate_public_ip = False
        
        # --- Security Groups ---
        sgs = list_security_groups_in_vpc(region, vpc_id)
        if not sgs:
            return f"❌ No security groups found in VPC {vpc_id}."
        
        print("🤖 🔒 Available Security Groups:")
        for i, sg in enumerate(sgs, 1):
            print(f"  {i}. {sg['name']} ({sg['id']})")
        
        sg_input = input("👉 Select a security group (number, name, or ID): ").strip()
        if sg_input.isdigit():
            sg_id = sgs[int(sg_input) - 1]["id"]
        else:
            match = next((sg for sg in sgs if sg["name"].lower() == sg_input.lower()
                         or sg["id"] == sg_input), None)
            if not match:
                return f"❌ Security Group '{sg_input}' not found."
            sg_id = match["id"]
        
        # --- Key Pairs ---
        keys = list_key_pairs(region)
        if not keys:
            return "❌ No key pairs found."
        
        print("🤖 🔑 Available Key Pairs:")
        for i, k in enumerate(keys, 1):
            print(f"  {i}. {k['name']}")
        
        key_input = input("👉 Select a key pair (number or name): ").strip()
        if key_input.isdigit():
            key_name = keys[int(key_input) - 1]["name"]
        else:
            match = next((k for k in keys if k["name"].lower() == key_input.lower()), None)
            if not match:
                return f"❌ Key pair '{key_input}' not found."
            key_name = match["name"]
        
        # --- Name ---
        base_name = params.get("Name") or input("🤖 📝 What base name should I assign to these instances? ")
        
        # --- Find latest AMI dynamically ---
        try:
            ami = get_latest_ami(region, os_choice)
        except Exception as e:
            return f"❌ Could not find AMI for {os_choice} in {region}: {str(e)}"
        
        # --- Cost Estimation ---
        cost_estimation = estimate_instance_cost(region, instance_type, 1, os_choice)
        if cost_estimation.get("error"):
            print(f"⚠️ Could not estimate cost: {cost_estimation.get('error')}")
        else:
            print(f"\n💰 Cost Estimation:")
            print(f"   • Price per hour: ${cost_estimation['price_per_hour']:.4f} {cost_estimation['currency']} ({cost_estimation['source']})")
            print(f"   • Estimated cost for 1 hour: ${cost_estimation['total_cost']:.4f} {cost_estimation['currency']}")
            print(f"   • Estimated cost for 24 hours: ${cost_estimation['total_cost'] * 24:.4f} {cost_estimation['currency']}")
            print(f"   • Estimated cost for 30 days: ${cost_estimation['total_cost'] * 24 * 30:.4f} {cost_estimation['currency']}")
        
        # --- Confirmation ---
        print("\n🤖 Please confirm the following before launch:")
        print(f"   Region: {region}")
        print(f"   VPC: {vpc_id}")
        print(f"   InstanceType: {instance_type}")
        print(f"   OS: {os_choice} (AMI {ami})")
        print(f"   Count: {instance_count} instance(s)")
        print(f"   Subnet: {subnet_id} ({'Public' if is_public_subnet else 'Private'})")
        print(f"   Public IP: {'Yes' if associate_public_ip else 'No'}")
        print(f"   SecurityGroup: {sg_id}")
        print(f"   KeyPair: {key_name}")
        print(f"   Base Name: {base_name}")
        confirm = input("👉 Proceed with launch? (yes/no): ").strip().lower()
        if confirm != "yes":
            return "❌ Launch cancelled."
        
        # --- Launch EC2 ---
        ec2 = boto3.client("ec2", region_name=region)
        try:
            resp = ec2.run_instances(
                ImageId=ami,
                InstanceType=instance_type,
                MinCount=instance_count,
                MaxCount=instance_count,
                KeyName=key_name,
                NetworkInterfaces=[{
                    "DeviceIndex": 0,
                    "SubnetId": subnet_id,
                    "Groups": [sg_id],
                    "AssociatePublicIpAddress": associate_public_ip
                }],
                TagSpecifications=[{
                    "ResourceType": "instance",
                    "Tags": [{"Key": "Name", "Value": base_name}]
                }]
            )
            
            # Extract all instance IDs
            instance_ids = [inst["InstanceId"] for inst in resp["Instances"]]
            
            # If multiple instances, add suffix to names
            if instance_count > 1:
                for i, instance_id in enumerate(instance_ids):
                    ec2.create_tags(
                        Resources=[instance_id],
                        Tags=[{"Key": "Name", "Value": f"{base_name}-{i+1}"}]
                    )
            
            return f"🎉 Successfully launched {instance_count} instance(s) in VPC {vpc_id}: {', '.join(instance_ids)}"
        except Exception as e:
            return f"❌ Failed to launch instances: {str(e)}"

    def list_vms(self, params):
        region = params.get("Region") or input("🤖 📍 Which region should I check?: ")
        
        # --- Select VPC ---
        vpc_id, error = self._select_vpc(region, params)
        if error:
            return error
        
        # Check if state is already provided in params
        state_filter = params.get("state")
        if not state_filter:
            state_filter = input("🤖 🔎 Do you want to see [running/stopped/all] instances?: ").strip().lower()
        
        instances = list_instances_in_vpc(region, vpc_id, state_filter)
        
        if not instances:
            return f"❌ No instances found in VPC {vpc_id}."
        
        print(f"📋 Instances in VPC {vpc_id}:")
        for idx, instance in enumerate(instances, 1):
            print(f"  {idx}. {instance['id']} ({instance['state']}) - {instance['name']}")
        
        return f"✅ Displayed {len(instances)} instances in VPC {vpc_id}."

    def delete_vm(self, params):
        region = params.get("Region") or input("🤖 📍 Which region should I use?: ")
        
        # --- Select VPC ---
        vpc_id, error = self._select_vpc(region, params)
        if error:
            return error
        
        # List running instances in the VPC
        instances = list_instances_in_vpc(region, vpc_id, "running")
        
        if not instances:
            return f"❌ No running instances to delete in VPC {vpc_id}."
        
        print(f"🤖 🗑️ Running instances in VPC {vpc_id}:")
        for idx, instance in enumerate(instances, 1):
            print(f"  {idx}. {instance['id']} - {instance['name']}")
        
        choice = input("👉 Select instance to terminate (number, ID, or Name): ").strip()
        if choice.isdigit():
            instance_id = instances[int(choice) - 1]["id"]
        else:
            match = next((i for i in instances if i["id"] == choice or i["name"].lower() == choice.lower()), None)
            if not match:
                return f"❌ Instance '{choice}' not found in VPC {vpc_id}."
            instance_id = match["id"]
        
        confirm = input(f"⚠️ Really terminate {instance_id}? (yes/no): ").strip().lower()
        if confirm != "yes":
            return "❌ Termination cancelled."
        
        ec2 = boto3.client("ec2", region_name=region)
        ec2.terminate_instances(InstanceIds=[instance_id])
        return f"🗑️ Termination requested for {instance_id} in VPC {vpc_id}."

    def estimate_vm_cost(self, params):
        region = params.get("Region") or input("🤖 📍 Which region should I check?: ")
        instance_type = params.get("InstanceType") or input("🤖 ⚙️ Which VM size do you want? (e.g., t3.micro, m5.large): ")
        os_choice = params.get("OS") or input("🤖 💿 Which operating system? (Amazon Linux / Ubuntu / Windows): ")
        
        hours_input = params.get("hours") or input("🤖 ⏱️ For how many hours? (default=1): ").strip()
        try:
            hours = int(hours_input) if hours_input else 1
            if hours < 1:
                hours = 1
        except ValueError:
            hours = 1
            print("⚠️ Invalid hours format. Using default of 1 hour.")
        
        count_input = params.get("count") or input("🤖 🔢 How many instances? (default=1): ").strip()
        try:
            count = int(count_input) if count_input else 1
            if count < 1:
                count = 1
        except ValueError:
            count = 1
            print("⚠️ Invalid count format. Using default of 1 instance.")
        
        # Get cost estimation
        cost_estimation = estimate_instance_cost(region, instance_type, hours, os_choice)
        
        if cost_estimation.get("error"):
            return f"❌ Could not estimate cost: {cost_estimation.get('error')}"
        
        # Calculate total cost for all instances
        total_cost = cost_estimation["total_cost"] * count
        
        print("\n💰 Cost Estimation:")
        print(f"   • Region: {region}")
        print(f"   • Instance Type: {instance_type}")
        print(f"   • Operating System: {os_choice}")
        print(f"   • Number of Instances: {count}")
        print(f"   • Duration: {hours} hour(s)")
        print(f"   • Price per hour per instance: ${cost_estimation['price_per_hour']:.4f} {cost_estimation['currency']} ({cost_estimation['source']})")
        print(f"   • Total estimated cost: ${total_cost:.4f} {cost_estimation['currency']}")
        
        # Show additional time frames
        if hours == 1:
            print(f"   • Estimated cost for 24 hours: ${total_cost * 24:.4f} {cost_estimation['currency']}")
            print(f"   • Estimated cost for 30 days: ${total_cost * 24 * 30:.4f} {cost_estimation['currency']}")
        
        return f"✅ Cost estimation completed"