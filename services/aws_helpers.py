import boto3
from botocore.exceptions import ClientError

def _get_ec2_client(region):
    """Get a cached EC2 client for the region"""
    if not hasattr(_get_ec2_client, 'clients'):
        _get_ec2_client.clients = {}
    
    if region not in _get_ec2_client.clients:
        _get_ec2_client.clients[region] = boto3.client("ec2", region_name=region)
    
    return _get_ec2_client.clients[region]

def get_latest_ami(region, os_choice):
    """Dynamically fetch the latest AMI for a given OS and region"""
    ec2 = boto3.client("ec2", region_name=region)
    if os_choice.lower() == "amazon linux":
        filters = [{"Name": "name", "Values": ["amzn2-ami-hvm-*-x86_64-gp2"]}]
        owners = ["amazon"]
    elif os_choice.lower() == "ubuntu":
        filters = [{"Name": "name", "Values": ["ubuntu/images/hvm-ssd/ubuntu-focal-20.04-amd64-server-*"]}]
        owners = ["099720109477"]  # Canonical
    elif os_choice.lower() == "windows":
        filters = [{"Name": "name", "Values": ["Windows_Server-2019-English-Full-Base-*"]}]
        owners = ["amazon"]
    else:
        raise ValueError(f"Unsupported OS: {os_choice}")
    images = ec2.describe_images(Owners=owners, Filters=filters)
    if not images["Images"]:
        raise RuntimeError(f"No AMIs found for {os_choice} in {region}")
    # Pick latest
    latest = sorted(images["Images"], key=lambda x: x["CreationDate"], reverse=True)[0]
    return latest["ImageId"]
def estimate_instance_cost(region, instance_type, hours=1, operating_system="Linux"):
    """
    Estimate the cost of running an EC2 instance using dynamic pricing data.
    Falls back to hardcoded pricing if API fails.
    """
    # Get pricing data
    pricing_data = get_pricing_data(region)
    
    # Default to Linux if OS is not Windows
    os_key = "Windows" if "windows" in operating_system.lower() else "Linux"
    
    try:
        # Get the price per hour from dynamic data
        price_per_hour = pricing_data.get(region, {}).get(instance_type, {}).get(os_key, 0)
        
        # If we didn't get dynamic pricing, fall back to hardcoded
        if price_per_hour == 0:
            price_per_hour = get_hardcoded_price(region, instance_type, os_key)
        
        # Calculate total cost
        total_cost = price_per_hour * hours
        
        return {
            "price_per_hour": price_per_hour,
            "total_cost": total_cost,
            "currency": "USD",
            "source": "dynamic" if pricing_data.get(region, {}).get(instance_type, {}).get(os_key, 0) > 0 else "hardcoded"
        }
    except Exception as e:
        print(f"⚠️ Error estimating cost: {str(e)}")
        # Fallback to hardcoded pricing
        price_per_hour = get_hardcoded_price(region, instance_type, os_key)
        total_cost = price_per_hour * hours
        return {
            "price_per_hour": price_per_hour,
            "total_cost": total_cost,
            "currency": "USD",
            "source": "hardcoded",
            "error": str(e)
        }

def get_hardcoded_price(region, instance_type, os_key):
    """Fallback hardcoded pricing data"""
    # Simplified pricing data (USD per hour)
    pricing_data = {
        "us-east-1": {
            "t3.micro": {"Linux": 0.0104, "Windows": 0.0136},
            "t3.small": {"Linux": 0.0208, "Windows": 0.0276},
            "t3.medium": {"Linux": 0.0416, "Windows": 0.0552},
            "t3.large": {"Linux": 0.0832, "Windows": 0.1104},
            "t3.xlarge": {"Linux": 0.1664, "Windows": 0.2208},
            "t3.2xlarge": {"Linux": 0.3328, "Windows": 0.4416},
            "m5.large": {"Linux": 0.096, "Windows": 0.192},
            "m5.xlarge": {"Linux": 0.192, "Windows": 0.384},
            "m5.2xlarge": {"Linux": 0.384, "Windows": 0.768},
            "m5.4xlarge": {"Linux": 0.768, "Windows": 1.536},
            "c5.large": {"Linux": 0.085, "Windows": 0.17},
            "c5.xlarge": {"Linux": 0.17, "Windows": 0.34},
            "c5.2xlarge": {"Linux": 0.34, "Windows": 0.68},
            "c5.4xlarge": {"Linux": 0.68, "Windows": 1.36},
        },
        "us-west-2": {
            "t3.micro": {"Linux": 0.0104, "Windows": 0.0136},
            "t3.small": {"Linux": 0.0208, "Windows": 0.0276},
            "t3.medium": {"Linux": 0.0416, "Windows": 0.0552},
            "t3.large": {"Linux": 0.0832, "Windows": 0.1104},
            "t3.xlarge": {"Linux": 0.1664, "Windows": 0.2208},
            "t3.2xlarge": {"Linux": 0.3328, "Windows": 0.4416},
            "m5.large": {"Linux": 0.096, "Windows": 0.192},
            "m5.xlarge": {"Linux": 0.192, "Windows": 0.384},
            "m5.2xlarge": {"Linux": 0.384, "Windows": 0.768},
            "m5.4xlarge": {"Linux": 0.768, "Windows": 1.536},
            "c5.large": {"Linux": 0.085, "Windows": 0.17},
            "c5.xlarge": {"Linux": 0.17, "Windows": 0.34},
            "c5.2xlarge": {"Linux": 0.34, "Windows": 0.68},
            "c5.4xlarge": {"Linux": 0.68, "Windows": 1.36},
        },
        # Add more regions as needed
    }
    
    return pricing_data.get(region, {}).get(instance_type, {}).get(os_key, 0)

def get_pricing_data(region):
    """
    Fetch EC2 pricing data from AWS Pricing API.
    Uses caching to avoid repeated API calls.
    """
    # This is a placeholder for the pricing API implementation
    # For now, return empty data to force fallback to hardcoded pricing
    return {}
def list_vpcs(region):
    """List all VPCs in a region"""
    try:
        ec2 = _get_ec2_client(region)
        response = ec2.describe_vpcs()
        vpcs = []
        for vpc in response['Vpcs']:
            name = next((t['Value'] for t in vpc.get('Tags', []) if t['Key'] == 'Name'), vpc['VpcId'])
            vpcs.append({
                'id': vpc['VpcId'],
                'name': name,
                'cidr': vpc['CidrBlock'],
                'is_default': vpc.get('IsDefault', False)
            })
        return vpcs
    except Exception as e:
        raise RuntimeError(f"Error listing VPCs: {str(e)}")

def list_subnets_in_vpc(region, vpc_id):
    """List all subnets in a specific VPC"""
    try:
        ec2 = _get_ec2_client(region)
        response = ec2.describe_subnets(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])
        subnets = []
        for subnet in response['Subnets']:
            name = next((t['Value'] for t in subnet.get('Tags', []) if t['Key'] == 'Name'), subnet['SubnetId'])
            # Determine if subnet is public or private
            is_public = False
            for tag in subnet.get('Tags', []):
                if tag['Key'] == 'Type' and tag['Value'] == 'Public':
                    is_public = True
                    break
            
            subnets.append({
                'id': subnet['SubnetId'],
                'name': name,
                'cidr': subnet['CidrBlock'],
                'az': subnet['AvailabilityZone'],
                'vpc_id': vpc_id,
                'is_public': is_public
            })
        return subnets
    except Exception as e:
        raise RuntimeError(f"Error listing subnets in VPC {vpc_id}: {str(e)}")

def list_security_groups_in_vpc(region, vpc_id):
    """List all security groups in a specific VPC"""
    try:
        ec2 = _get_ec2_client(region)
        response = ec2.describe_security_groups(Filters=[{'Name': 'vpc-id', 'Values': [vpc_id]}])
        sgs = []
        for sg in response['SecurityGroups']:
            sgs.append({
                'id': sg['GroupId'],
                'name': sg.get('GroupName', 'Unnamed'),
                'description': sg.get('Description', ''),
                'vpc_id': vpc_id
            })
        return sgs
    except Exception as e:
        raise RuntimeError(f"Error listing security groups in VPC {vpc_id}: {str(e)}")

def list_key_pairs(region):
    """List all key pairs in a region"""
    try:
        ec2 = _get_ec2_client(region)
        response = ec2.describe_key_pairs()
        return [{"name": kp['KeyName']} for kp in response['KeyPairs']]
    except Exception as e:
        raise RuntimeError(f"Error listing key pairs: {str(e)}")

def list_instances_in_vpc(region, vpc_id, state_filter=None):
    """List all instances in a specific VPC"""
    try:
        ec2 = _get_ec2_client(region)
        filters = [{'Name': 'vpc-id', 'Values': [vpc_id]}]
        
        if state_filter in ["running", "stopped"]:
            filters.append({"Name": "instance-state-name", "Values": [state_filter]})
        
        response = ec2.describe_instances(Filters=filters)
        instances = []
        for reservation in response['Reservations']:
            for instance in reservation['Instances']:
                name = next((t['Value'] for t in instance.get('Tags', []) if t['Key'] == 'Name'), 'Unnamed')
                instances.append({
                    'id': instance['InstanceId'],
                    'state': instance['State']['Name'],
                    'name': name,
                    'vpc_id': vpc_id
                })
        return instances
    except Exception as e:
        raise RuntimeError(f"Error listing instances in VPC {vpc_id}: {str(e)}")

# Keep existing functions for backward compatibility
def list_subnets(region):
    """List all subnets in a region (legacy function)"""
    try:
        ec2 = _get_ec2_client(region)
        response = ec2.describe_subnets()
        subnets = []
        for s in response['Subnets']:
            name = next((t['Value'] for t in s.get('Tags', []) if t['Key'] == 'Name'), None)
            subnets.append({
                "id": s["SubnetId"],
                "name": name or "Unnamed",
                "cidr": s["CidrBlock"],
                "vpc_id": s["VpcId"],
                "available_ips": s["AvailableIpAddressCount"]
            })
        return subnets
    except Exception as e:
        raise RuntimeError(f"Error listing subnets: {str(e)}")

def list_security_groups(region):
    """List all security groups in a region (legacy function)"""
    try:
        ec2 = _get_ec2_client(region)
        response = ec2.describe_security_groups()
        sgs = []
        for sg in response['SecurityGroups']:
            sgs.append({
                "id": sg["GroupId"],
                "name": sg.get("GroupName", "Unnamed"),
                "description": sg.get("Description", ""),
                "vpc_id": sg.get("VpcId", "")
            })
        return sgs
    except Exception as e:
        raise RuntimeError(f"Error listing security groups: {str(e)}")

def list_instances(region, state_filter=None):
    """List all instances in a region (legacy function)"""
    try:
        ec2 = _get_ec2_client(region)
        filters = []
        
        if state_filter in ["running", "stopped"]:
            filters = [{"Name": "instance-state-name", "Values": [state_filter]}]
        
        response = ec2.describe_instances(Filters=filters)
        instances = []
        for reservation in response['Reservations']:
            for instance in reservation['Instances']:
                name = next((t['Value'] for t in instance.get('Tags', []) if t['Key'] == 'Name'), None)
                instances.append({
                    "id": instance['InstanceId'],
                    "state": instance['State']['Name'],
                    "name": name or "Unnamed"
                })
        return instances
    except Exception as e:
        raise RuntimeError(f"Error listing instances: {str(e)}")