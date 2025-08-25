import boto3
import time
import json

class AWSVPCService:
    def __init__(self):
        self.client = None
    
    def _get_client(self, region):
        """Get EC2 client for the specified region"""
        if self.client is None or self.client.region_name != region:
            self.client = boto3.client('ec2', region_name=region)
        return self.client
    
    def create_vpc(self, params):
        """Create a VPC with subnets, internet gateway, and NAT gateway"""
        region = params.get("Region") or input("🤖 📍 Which region should I use? (e.g., us-east-1, us-west-2): ")
        
        # Get VPC parameters
        az_count = params.get("az_count") or int(input("🤖 🌐 How many Availability Zones? (1-3): "))
        az_count = max(1, min(3, az_count))  # Limit to 1-3 AZs
        
        private_subnet_count = params.get("private_subnet_count") or int(input("🤖 🔒 How many private subnets per AZ? (1-3): "))
        private_subnet_count = max(1, min(3, private_subnet_count))
        
        public_subnet_count = params.get("public_subnet_count") or int(input("🤖 🌐 How many public subnets per AZ? (0-3): "))
        public_subnet_count = max(0, min(3, public_subnet_count))
        
        if public_subnet_count == 0:
            create_igw = False
            create_nat = False
        else:
            create_igw = input("🤖 🌐 Create Internet Gateway? (yes/no): ").strip().lower() == "yes"
            create_nat = input("🤖 🔀 Create NAT Gateway? (yes/no): ").strip().lower() == "yes"
        
        vpc_name = params.get("Name") or input("🤖 📝 VPC Name: ")
        
        # CIDR blocks
        vpc_cidr = input("🤖 🌐 VPC CIDR block (default: 10.0.0.0/16): ") or "10.0.0.0/16"
        
        # Confirmation
        print("\n🤖 Please confirm the following VPC configuration:")
        print(f"   Region: {region}")
        print(f"   Availability Zones: {az_count}")
        print(f"   Private Subnets per AZ: {private_subnet_count}")
        print(f"   Public Subnets per AZ: {public_subnet_count}")
        print(f"   Internet Gateway: {'Yes' if create_igw else 'No'}")
        print(f"   NAT Gateway: {'Yes' if create_nat else 'No'}")
        print(f"   VPC Name: {vpc_name}")
        print(f"   VPC CIDR: {vpc_cidr}")
        confirm = input("👉 Proceed with VPC creation? (yes/no): ").strip().lower()
        if confirm != "yes":
            return "❌ VPC creation cancelled."
        
        # Create VPC
        ec2 = self._get_client(region)
        try:
            # Create VPC
            print("🔄 Creating VPC...")
            vpc_response = ec2.create_vpc(
                CidrBlock=vpc_cidr,
                AmazonProvidedIpv6CidrBlock=False,
                TagSpecifications=[
                    {
                        'ResourceType': 'vpc',
                        'Tags': [
                            {
                                'Key': 'Name',
                                'Value': vpc_name
                            },
                        ]
                    },
                ]
            )
            vpc_id = vpc_response['Vpc']['VpcId']
            
            # Wait for VPC to be available
            waiter = ec2.get_waiter('vpc_available')
            waiter.wait(VpcIds=[vpc_id])
            
            # Enable DNS support and hostnames
            ec2.modify_vpc_attribute(
                VpcId=vpc_id,
                EnableDnsSupport={'Value': True}
            )
            ec2.modify_vpc_attribute(
                VpcId=vpc_id,
                EnableDnsHostnames={'Value': True}
            )
            
            # Get availability zones
            azs = [az['ZoneName'] for az in ec2.describe_availability_zones()['AvailabilityZones'][:az_count]]
            
            # Create subnets
            private_subnets = []
            public_subnets = []
            
            # Calculate CIDR blocks for subnets
            vpc_base = vpc_cidr.split('.')[0:2]  # e.g., ['10', '0']
            
            for i, az in enumerate(azs):
                # Create private subnets
                for j in range(private_subnet_count):
                    subnet_cidr = f"{vpc_base[0]}.{vpc_base[1]}.{i * 4 + j * 2 + 0}.0/24"
                    print(f"🔄 Creating private subnet in {az}: {subnet_cidr}")
                    subnet_response = ec2.create_subnet(
                        VpcId=vpc_id,
                        AvailabilityZone=az,
                        CidrBlock=subnet_cidr,
                        TagSpecifications=[
                            {
                                'ResourceType': 'subnet',
                                'Tags': [
                                    {
                                        'Key': 'Name',
                                        'Value': f"{vpc_name}-private-{az[-1:]}-{j+1}"
                                    },
                                    {
                                        'Key': 'Type',
                                        'Value': 'Private'
                                    }
                                ]
                            },
                        ]
                    )
                    private_subnets.append({
                        'id': subnet_response['Subnet']['SubnetId'],
                        'az': az,
                        'cidr': subnet_cidr,
                        'name': f"{vpc_name}-private-{az[-1:]}-{j+1}"
                    })
                
                # Create public subnets
                for j in range(public_subnet_count):
                    subnet_cidr = f"{vpc_base[0]}.{vpc_base[1]}.{i * 4 + j * 2 + 1}.0/24"
                    print(f"🔄 Creating public subnet in {az}: {subnet_cidr}")
                    subnet_response = ec2.create_subnet(
                        VpcId=vpc_id,
                        AvailabilityZone=az,
                        CidrBlock=subnet_cidr,
                        TagSpecifications=[
                            {
                                'ResourceType': 'subnet',
                                'Tags': [
                                    {
                                        'Key': 'Name',
                                        'Value': f"{vpc_name}-public-{az[-1:]}-{j+1}"
                                    },
                                    {
                                        'Key': 'Type',
                                        'Value': 'Public'
                                    }
                                ]
                            },
                        ]
                    )
                    public_subnets.append({
                        'id': subnet_response['Subnet']['SubnetId'],
                        'az': az,
                        'cidr': subnet_cidr,
                        'name': f"{vpc_name}-public-{az[-1:]}-{j+1}"
                    })
            
            # Create Internet Gateway if needed
            igw_id = None
            if create_igw:
                print("🔄 Creating Internet Gateway...")
                igw_response = ec2.create_internet_gateway(
                    TagSpecifications=[
                        {
                            'ResourceType': 'internet-gateway',
                            'Tags': [
                                {
                                    'Key': 'Name',
                                    'Value': f"{vpc_name}-igw"
                                },
                            ]
                        },
                    ]
                )
                igw_id = igw_response['InternetGateway']['InternetGatewayId']
                
                # Attach IGW to VPC
                ec2.attach_internet_gateway(
                    InternetGatewayId=igw_id,
                    VpcId=vpc_id
                )
            
            # Create NAT Gateway if needed
            nat_gateway_id = None
            nat_eip_id = None
            if create_nat and public_subnets:
                print("🔄 Creating NAT Gateway...")
                # Allocate Elastic IP for NAT Gateway
                eip_response = ec2.allocate_address(
                    Domain='vpc',
                    TagSpecifications=[
                        {
                            'ResourceType': 'elastic-ip',
                            'Tags': [
                                {
                                    'Key': 'Name',
                                    'Value': f"{vpc_name}-nat-eip"
                                },
                            ]
                        },
                    ]
                )
                nat_eip_id = eip_response['AllocationId']
                
                # Create NAT Gateway in the first public subnet
                nat_response = ec2.create_nat_gateway(
                    SubnetId=public_subnets[0]['id'],
                    AllocationId=nat_eip_id,
                    TagSpecifications=[
                        {
                            'ResourceType': 'natgateway',
                            'Tags': [
                                {
                                    'Key': 'Name',
                                    'Value': f"{vpc_name}-nat"
                                },
                            ]
                        },
                    ]
                )
                nat_gateway_id = nat_response['NatGateway']['NatGatewayId']
                
                # Wait for NAT Gateway to be available
                waiter = ec2.get_waiter('nat_gateway_available')
                waiter.wait(NatGatewayIds=[nat_gateway_id])
            
            # Create route tables
            # Public route table
            public_rtb_id = None
            if create_igw:
                print("🔄 Creating public route table...")
                public_rtb_response = ec2.create_route_table(
                    VpcId=vpc_id,
                    TagSpecifications=[
                        {
                            'ResourceType': 'route-table',
                            'Tags': [
                                {
                                    'Key': 'Name',
                                    'Value': f"{vpc_name}-public-rtb"
                                },
                                {
                                    'Key': 'Type',
                                    'Value': 'Public'
                                }
                            ]
                        },
                    ]
                )
                public_rtb_id = public_rtb_response['RouteTable']['RouteTableId']
                
                # Add route to Internet Gateway
                ec2.create_route(
                    RouteTableId=public_rtb_id,
                    DestinationCidrBlock='0.0.0.0/0',
                    GatewayId=igw_id
                )
                
                # Associate public subnets with public route table
                for subnet in public_subnets:
                    ec2.associate_route_table(
                        RouteTableId=public_rtb_id,
                        SubnetId=subnet['id']
                    )
            
            # Private route tables (one per AZ)
            private_rtbs = []
            for i, az in enumerate(azs):
                print(f"🔄 Creating private route table for {az}...")
                private_rtb_response = ec2.create_route_table(
                    VpcId=vpc_id,
                    TagSpecifications=[
                        {
                            'ResourceType': 'route-table',
                            'Tags': [
                                {
                                    'Key': 'Name',
                                    'Value': f"{vpc_name}-private-rtb-{az[-1:]}"
                                },
                                {
                                    'Key': 'Type',
                                    'Value': 'Private'
                                }
                            ]
                        },
                    ]
                )
                private_rtb_id = private_rtb_response['RouteTable']['RouteTableId']
                private_rtbs.append({
                    'id': private_rtb_id,
                    'az': az
                })
                
                # Add route to NAT Gateway if it exists
                if create_nat and nat_gateway_id:
                    ec2.create_route(
                        RouteTableId=private_rtb_id,
                        DestinationCidrBlock='0.0.0.0/0',
                        NatGatewayId=nat_gateway_id
                    )
                
                # Associate private subnets in this AZ with the private route table
                for subnet in private_subnets:
                    if subnet['az'] == az:
                        ec2.associate_route_table(
                            RouteTableId=private_rtb_id,
                            SubnetId=subnet['id']
                        )
            
            # Create security groups
            # Public security group (for public subnets)
            public_sg_id = None
            if public_subnets:
                print("🔄 Creating public security group...")
                public_sg_response = ec2.create_security_group(
                    GroupName=f"{vpc_name}-public-sg",
                    Description="Security group for public subnets",
                    VpcId=vpc_id,
                    TagSpecifications=[
                        {
                            'ResourceType': 'security-group',
                            'Tags': [
                                {
                                    'Key': 'Name',
                                    'Value': f"{vpc_name}-public-sg"
                                },
                                {
                                    'Key': 'Type',
                                    'Value': 'Public'
                                }
                            ]
                        },
                    ]
                )
                public_sg_id = public_sg_response['GroupId']
                
                # Add inbound rules
                ec2.authorize_security_group_ingress(
                    GroupId=public_sg_id,
                    IpPermissions=[
                        {
                            'IpProtocol': 'tcp',
                            'FromPort': 22,
                            'ToPort': 22,
                            'IpRanges': [{'CidrIp': '0.0.0.0/0'}]
                        },
                        {
                            'IpProtocol': 'tcp',
                            'FromPort': 80,
                            'ToPort': 80,
                            'IpRanges': [{'CidrIp': '0.0.0.0/0'}]
                        },
                        {
                            'IpProtocol': 'tcp',
                            'FromPort': 443,
                            'ToPort': 443,
                            'IpRanges': [{'CidrIp': '0.0.0.0/0'}]
                        }
                    ]
                )
            
            # Private security group (for private subnets)
            private_sg_id = None
            if private_subnets:
                print("🔄 Creating private security group...")
                private_sg_response = ec2.create_security_group(
                    GroupName=f"{vpc_name}-private-sg",
                    Description="Security group for private subnets",
                    VpcId=vpc_id,
                    TagSpecifications=[
                        {
                            'ResourceType': 'security-group',
                            'Tags': [
                                {
                                    'Key': 'Name',
                                    'Value': f"{vpc_name}-private-sg"
                                },
                                {
                                    'Key': 'Type',
                                    'Value': 'Private'
                                }
                            ]
                        },
                    ]
                )
                private_sg_id = private_sg_response['GroupId']
                
                # Add inbound rules (allow traffic from VPC and public subnets)
                ec2.authorize_security_group_ingress(
                    GroupId=private_sg_id,
                    IpPermissions=[
                        {
                            'IpProtocol': '-1',  # All traffic
                            'UserIdGroupPairs': [
                                {
                                    'GroupId': private_sg_id,  # Allow from itself
                                }
                            ]
                        }
                    ]
                )
                
                # If public security group exists, allow traffic from it
                if public_sg_id:
                    ec2.authorize_security_group_ingress(
                        GroupId=private_sg_id,
                        IpPermissions=[
                            {
                                'IpProtocol': '-1',  # All traffic
                                'UserIdGroupPairs': [
                                    {
                                        'GroupId': public_sg_id,
                                    }
                                ]
                            }
                        ]
                    )
            
            # Summary
            print("\n✅ VPC creation completed successfully!")
            print(f"   VPC ID: {vpc_id}")
            print(f"   VPC Name: {vpc_name}")
            print(f"   VPC CIDR: {vpc_cidr}")
            
            if private_subnets:
                print(f"   Private Subnets: {len(private_subnets)}")
                for subnet in private_subnets:
                    print(f"     - {subnet['name']} ({subnet['id']}) in {subnet['az']}")
            
            if public_subnets:
                print(f"   Public Subnets: {len(public_subnets)}")
                for subnet in public_subnets:
                    print(f"     - {subnet['name']} ({subnet['id']}) in {subnet['az']}")
            
            if igw_id:
                print(f"   Internet Gateway: {igw_id}")
            
            if nat_gateway_id:
                print(f"   NAT Gateway: {nat_gateway_id}")
            
            if private_rtbs:
                print(f"   Private Route Tables: {len(private_rtbs)}")
                for rtb in private_rtbs:
                    print(f"     - {rtb['id']} for {rtb['az']}")
            
            if public_rtb_id:
                print(f"   Public Route Table: {public_rtb_id}")
            
            if private_sg_id:
                print(f"   Private Security Group: {private_sg_id}")
            
            if public_sg_id:
                print(f"   Public Security Group: {public_sg_id}")
            
            return f"✅ VPC '{vpc_name}' created successfully with ID {vpc_id}"
            
        except Exception as e:
            return f"❌ Failed to create VPC: {str(e)}"