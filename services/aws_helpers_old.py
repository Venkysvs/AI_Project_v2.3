import boto3
from botocore.exceptions import ClientError

def _get_ec2_client(region):
    """Get a cached EC2 client for the region"""
    if not hasattr(_get_ec2_client, 'clients'):
        _get_ec2_client.clients = {}
    
    if region not in _get_ec2_client.clients:
        _get_ec2_client.clients[region] = boto3.client("ec2", region_name=region)
    
    return _get_ec2_client.clients[region]

def list_subnets(region):
    """List all subnets in a region with pagination support"""
    if not region or not isinstance(region, str):
        raise ValueError("Region must be a non-empty string")
    
    try:
        ec2 = _get_ec2_client(region)
        subnets = []
        paginator = ec2.get_paginator('describe_subnets')
        
        for page in paginator.paginate():
            for s in page["Subnets"]:
                name = next((t["Value"] for t in s.get("Tags", []) if t["Key"] == "Name"), None)
                subnets.append({
                    "id": s["SubnetId"],
                    "name": name or "Unnamed",
                    "cidr": s["CidrBlock"],
                    "vpc_id": s["VpcId"],
                    "available_ips": s["AvailableIpAddressCount"]
                })
        return subnets
    except ClientError as e:
        if e.response['Error']['Code'] == 'UnauthorizedOperation':
            raise PermissionError(f"Missing EC2 permissions: {str(e)}")
        elif e.response['Error']['Code'] == 'InvalidParameterValue':
            raise ValueError(f"Invalid region '{region}': {str(e)}")
        else:
            raise RuntimeError(f"AWS API error: {str(e)}")

def list_security_groups(region):
    """List all security groups in a region with pagination support"""
    if not region or not isinstance(region, str):
        raise ValueError("Region must be a non-empty string")
    
    try:
        ec2 = _get_ec2_client(region)
        sgs = []
        paginator = ec2.get_paginator('describe_security_groups')
        
        for page in paginator.paginate():
            for sg in page["SecurityGroups"]:
                sgs.append({
                    "id": sg["GroupId"],
                    "name": sg.get("GroupName", "Unnamed"),
                    "description": sg.get("Description", ""),
                    "vpc_id": sg.get("VpcId", "")
                })
        return sgs
    except ClientError as e:
        if e.response['Error']['Code'] == 'UnauthorizedOperation':
            raise PermissionError(f"Missing EC2 permissions: {str(e)}")
        elif e.response['Error']['Code'] == 'InvalidParameterValue':
            raise ValueError(f"Invalid region '{region}': {str(e)}")
        else:
            raise RuntimeError(f"AWS API error: {str(e)}")

def list_key_pairs(region):
    """List all key pairs in a region"""
    if not region or not isinstance(region, str):
        raise ValueError("Region must be a non-empty string")
    
    try:
        ec2 = _get_ec2_client(region)
        resp = ec2.describe_key_pairs()
        return [{"name": k["KeyName"]} for k in resp["KeyPairs"]]
    except ClientError as e:
        if e.response['Error']['Code'] == 'UnauthorizedOperation':
            raise PermissionError(f"Missing EC2 permissions: {str(e)}")
        elif e.response['Error']['Code'] == 'InvalidParameterValue':
            raise ValueError(f"Invalid region '{region}': {str(e)}")
        else:
            raise RuntimeError(f"AWS API error: {str(e)}")

def list_instances(region, state_filter=None):
    """List EC2 instances in a region with optional state filtering"""
    if not region or not isinstance(region, str):
        raise ValueError("Region must be a non-empty string")
    
    valid_states = [None, "running", "stopped", "all"]
    if state_filter not in valid_states:
        raise ValueError(f"Invalid state_filter. Must be one of {valid_states}")
    
    try:
        ec2 = _get_ec2_client(region)
        filters = []
        
        # Only add filter if state is specified and not "all"
        if state_filter in ["running", "stopped"]:
            filters = [{"Name": "instance-state-name", "Values": [state_filter]}]
        
        instances = []
        paginator = ec2.get_paginator('describe_instances')
        
        for page in paginator.paginate(Filters=filters):
            for r in page["Reservations"]:
                for inst in r["Instances"]:
                    name = next((t["Value"] for t in inst.get("Tags", []) if t["Key"] == "Name"), None)
                    instances.append({
                        "id": inst["InstanceId"],
                        "state": inst["State"]["Name"],
                        "name": name or "Unnamed"
                    })
        return instances
    except ClientError as e:
        if e.response['Error']['Code'] == 'UnauthorizedOperation':
            raise PermissionError(f"Missing EC2 permissions: {str(e)}")
        elif e.response['Error']['Code'] == 'InvalidParameterValue':
            raise ValueError(f"Invalid region '{region}': {str(e)}")
        else:
            raise RuntimeError(f"AWS API error: {str(e)}")
def get_subnet_route_table(region, subnet_id):
    """Get the route table associated with a subnet"""
    try:
        ec2 = _get_ec2_client(region)
        
        # Get the subnet's route table
        response = ec2.describe_route_tables(
            Filters=[
                {'Name': 'association.subnet-id', 'Values': [subnet_id]}
            ]
        )
        
        # If no explicit association, get the main route table for the VPC
        if not response['RouteTables']:
            # Get the VPC ID for this subnet
            subnet_response = ec2.describe_subnets(SubnetIds=[subnet_id])
            vpc_id = subnet_response['Subnets'][0]['VpcId']
            
            # Get the main route table for the VPC
            response = ec2.describe_route_tables(
                Filters=[
                    {'Name': 'vpc-id', 'Values': [vpc_id]},
                    {'Name': 'association.main', 'Values': ['true']}
                ]
            )
        
        return response['RouteTables'][0] if response['RouteTables'] else None
        
    except Exception as e:
        raise RuntimeError(f"Error getting route table for subnet {subnet_id}: {str(e)}")            