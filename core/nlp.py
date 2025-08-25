import re

def parse_intent(text):
    """
    NLP parser that detects intents for VM and VPC operations.
    """
    text = text.lower()
    intent = None
    params = {}

    # VPC-specific intent detection (check this first)
    if "vpc" in text or "virtual private cloud" in text:
        if "create" in text or "launch" in text or "deploy" in text:
            intent = "create_vpc"
    # VM-related intents
    elif "create" in text or "launch" in text or "deploy" in text:
        intent = "create_vm"
    elif "delete" in text or "terminate" in text or "remove" in text:
        intent = "delete_vm"
    elif "list" in text or "show" in text or "get" in text:
        intent = "list_vm"
    elif "cost" in text or "price" in text or "estimate" in text:
        intent = "estimate_cost"

    # Cloud provider
    if "aws" in text or "amazon" in text:
        params["Provider"] = "AWS"
    elif "azure" in text:
        params["Provider"] = "Azure"
    elif "gcp" in text or "google" in text:
        params["Provider"] = "GCP"

    # Region
    match = re.search(r"(us|eu|ap|sa|ca|af|me)-\w+-\d", text)
    if match:
        params["Region"] = match.group(0)

    # VPC ID extraction - only if it looks like a real VPC ID
    vpc_id_match = re.search(r'(vpc-[a-f0-9]{8,17})', text)
    if vpc_id_match:
        params["VpcId"] = vpc_id_match.group(1)
    
    # VPC name extraction - improved pattern to avoid matching cloud provider names
    # Look for VPC name in quotes first
    vpc_name_quoted_match = re.search(r'["\']([^"\']+)["\']', text)
    if vpc_name_quoted_match:
        params["VpcName"] = vpc_name_quoted_match.group(1)
    else:
        # Look for VPC name after "in" but exclude cloud provider names
        # Pattern: "list vms in <vpc_name>" where vpc_name is not a cloud provider
        vpc_name_patterns = [
            r'in\s+([a-zA-Z0-9_\-\s]+?)\s+(?:vpc)?$',  # "list vms in MyVPC" or "list vms in MyVPC vpc"
            r'in\s+([a-zA-Z0-9_\-\s]+?)\s+in\s+(?:aws|azure|gcp)',  # "list vms in MyVPC in aws"
        ]
        
        for pattern in vpc_name_patterns:
            vpc_name_match = re.search(pattern, text)
            if vpc_name_match:
                vpc_name = vpc_name_match.group(1).strip()
                # Exclude cloud provider names
                if vpc_name.lower() not in ['aws', 'amazon', 'azure', 'gcp', 'google']:
                    params["VpcName"] = vpc_name
                    break

    # VPC-specific parameters
    if intent == "create_vpc":
        # Extract number of AZs
        az_match = re.search(r'(\d+)\s*availability\s*zone', text)
        if az_match:
            params["az_count"] = int(az_match.group(1))
        else:
            az_match = re.search(r'(\d+)\s*az', text)
            if az_match:
                params["az_count"] = int(az_match.group(1))
        
        # Extract number of private subnets
        private_match = re.search(r'(\d+)\s*private\s*subnet', text)
        if private_match:
            params["private_subnet_count"] = int(private_match.group(1))
        
        # Extract number of public subnets
        public_match = re.search(r'(\d+)\s*public\s*subnet', text)
        if public_match:
            params["public_subnet_count"] = int(public_match.group(1))

    # Instance type (for VM operations)
    match = re.search(r"(t2|t3|m5|c5)\.\w+", text)
    if match:
        params["InstanceType"] = match.group(0)

    # OS (for VM operations)
    if "amazon linux" in text:
        params["OS"] = "Amazon Linux"
    elif "ubuntu" in text:
        params["OS"] = "Ubuntu"
    elif "windows" in text:
        params["OS"] = "Windows"

    # Count extraction for create_vm and estimate_cost
    if intent in ["create_vm", "estimate_cost"]:
        # Look for number patterns followed by vm/instance/server
        count_match = re.search(r'\b(\d+)\s*(?:vm|instance|server)s?\b', text)
        if count_match:
            params["count"] = int(count_match.group(1))
        else:
            # Also handle simple numbers before vm
            count_match = re.search(r'\b(\d+)\s+vm\b', text)
            if count_match:
                params["count"] = int(count_match.group(1))

    # Hours extraction for estimate_cost
    if intent == "estimate_cost":
        # Look for hours patterns
        hours_match = re.search(r'(\d+)\s*hours?', text)
        if hours_match:
            params["hours"] = int(hours_match.group(1))
        else:
            # Also handle "for X hours"
            hours_match = re.search(r'for\s+(\d+)\s*hours?', text)
            if hours_match:
                params["hours"] = int(hours_match.group(1))

    # State filtering for list_vm
    if intent == "list_vm":
        if "all" in text or "every" in text:
            params["state"] = "all"
        elif "running" in text or "active" in text:
            params["state"] = "running"
        elif "stopped" in text or "halted" in text or "inactive" in text:
            params["state"] = "stopped"

    return intent, params