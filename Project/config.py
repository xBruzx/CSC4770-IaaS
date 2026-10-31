import os

#Reads the hyporviser environment variable, "fake" simulates VMs for the sake of moving on to making the frontend and API
HYPERVISOR = os.getenv("HYPERVISOR", "fake")

# Resources held back for the host OS 
HOST_RESERVED_MEMORY_MB = 2048   
HOST_RESERVED_DISK_GB = 10       

#vCPUs allowed per physical core
CPU_OVERCOMMIT_RATIO = 1.0

#Folder (drive) where VM disks will live, checks free space for capacity
VM_STORAGE_PATH = os.getenv("VM_STORAGE_PATH", "/")

#VM sizes offered with each key (small and medium) 
TEMPLATES = {
    "small":  {"id": "small",  "name": "Ubuntu Server (small)",  "vcpus": 1, "memory_mb": 1024, "disk_gb": 10},
    "medium": {"id": "medium", "name": "Ubuntu Server (medium)", "vcpus": 2, "memory_mb": 2048, "disk_gb": 20},
}

# How many seconds the fake hypervisor pretends booting takes before a VM, switches from "provisioning" to "running" and gets an IP
FAKE_BOOT_SECONDS = 5
