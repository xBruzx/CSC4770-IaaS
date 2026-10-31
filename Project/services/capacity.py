import config

#Capacity: how many VMs of a given size fit on the host
def compute_capacity(host, active_vms, template):
    cpu_total = host["cpus"] * config.CPU_OVERCOMMIT_RATIO
    mem_total = host["memory_mb"] - config.HOST_RESERVED_MEMORY_MB

    # free disk doesn't include space our own VMs already took, so add it back
    used_disk = sum(vm["disk_gb"] for vm in active_vms)
    disk_total = host["disk_free_gb"] + used_disk - config.HOST_RESERVED_DISK_GB

    totals = {"cpu": cpu_total, "memory": mem_total, "disk": disk_total}
    used = {
        "cpu": sum(vm["vcpus"] for vm in active_vms),
        "memory": sum(vm["memory_mb"] for vm in active_vms),
        "disk": used_disk,
    }
    need = {"cpu": template["vcpus"], "memory": template["memory_mb"], "disk": template["disk_gb"]}

    max_by = {r: max(0, int(totals[r] // need[r])) for r in totals}
    remaining_by = {r: max(0, int((totals[r] - used[r]) // need[r])) for r in totals}
    #bottleneck resource
    limiting = min(max_by, key=max_by.get)  
    return {
        "active_vms": len(active_vms),
        "max_vms": max_by[limiting],
        "remaining_vms": min(remaining_by.values()),
        "template_id": template["id"],
        "limiting_resource": limiting,
        "host": host,
        "settings": {
            "cpu_overcommit_ratio": config.CPU_OVERCOMMIT_RATIO,
            "reserved_memory_mb": config.HOST_RESERVED_MEMORY_MB,
            "reserved_disk_gb": config.HOST_RESERVED_DISK_GB,
        },
    }