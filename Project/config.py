import os

# Hypervisor mode: "fake" or "libvirt"
HYPERVISOR = os.getenv("HYPERVISOR", "libvirt")

# Simulated VM boot time in seconds
FAKE_BOOT_SECONDS = 5

# Resources held back for the host OS 
HOST_RESERVED_MEMORY_MB = 2048   
HOST_RESERVED_DISK_GB = 10       

#vCPUs allowed per physical core
CPU_OVERCOMMIT_RATIO = 1.0

#Folder (drive) where VM disks will live, checks free space for capacity
VM_STORAGE_PATH = os.getenv("VM_STORAGE_PATH", "/var/lib/libvirt/images")

#libvirt storage pool for that folder (the backend creates and deletes VM disks through it)
STORAGE_POOL = os.getenv("STORAGE_POOL", "default")

#Ubuntu cloud image every VM's disk is built on top of
BASE_IMAGE_PATH = "/var/lib/libvirt/images/base/noble-server-cloudimg-amd64.img"

#Host bridge the VMs plug into 
BRIDGE_NAME = "br0"

#User created in every VM
SSH_USER = "ubuntu"
#Password for SSH_USER for login without key
VM_PASSWORD = os.getenv("VM_PASSWORD", "csc4770-demo")

#VM sizes offered with each key (small and medium) 
TEMPLATES = {
    "small":  {"id": "small",  "name": "Ubuntu Server (small)",  "vcpus": 1, "memory_mb": 1024, "disk_gb": 10},
    "medium": {"id": "medium", "name": "Ubuntu Server (medium)", "vcpus": 2, "memory_mb": 2048, "disk_gb": 20},
}
