import itertools  
import os          
import shutil      
import uuid        
from datetime import datetime, timezone  
import psutil      
import config     


def _now():
    return datetime.now(timezone.utc)


def _real_host_info():
    #Actual CPU/RAM/disk of the machine running the backend
    return {
        #Logical cores which includes hyperthreads
        "cpus": psutil.cpu_count(logical=True) or os.cpu_count() or 1,
        #Totall RAM in bytes converted to MB
        "memory_mb": psutil.virtual_memory().total // (1024 * 1024),
        #Free space on the VM storage drive, bytes to GB, rounded to 1 decimal
        "disk_free_gb": round(shutil.disk_usage(config.VM_STORAGE_PATH).free / 1024**3, 1),
    }

class LibvirtHypervisor:
    def __init__(self, uri="qemu:///system"):
        import libvirt
        self.libvirt = libvirt          
        #Connect to the system-wide QEMU hypervisor 
        self.conn = libvirt.open(uri)

    def host_info(self):
        info = _real_host_info()   
        #getInfo() returns a list of cpu model, memory MB, cpu count, MHz
        _model, mem_mb, cpus, *_ = self.conn.getInfo()
        info.update(cpus=cpus, memory_mb=mem_mb)   
        return info

    def list_vms(self):
        #listAllDomains(): every VM libvirt knows about 
        return [self._to_dict(d) for d in self.conn.listAllDomains()]

    def get_vm(self, vm_id):
        try:
            #looks the VM up by UUID
            return self._to_dict(self.conn.lookupByUUIDString(vm_id))
        except self.libvirt.libvirtError:
            return None   #raises an error if the UUID doesn't exist

    def create_vm(self, name, template, ssh_public_key=None):
        #TODO: implement VM creation for QEMU or other
        
        raise NotImplementedError("VM creation notup yet")

    def destroy_vm(self, vm_id):
        dom = self.conn.lookupByUUIDString(vm_id)   
        if dom.isActive():
            dom.destroy()    
        dom.undefine()       
        #TODO: delete the overlay disk and seed ISO
        return True

    def _to_dict(self, dom):
        #returns state, max memory KB, memory KB, vCPU count, and CPU time
        state, _max_mem_kb, mem_kb, vcpus, _cpu_time = dom.info()
        ip = None
        #only running VMs can have an IP
        if dom.isActive():   
            try:
                #Find which IP is leased to VM
                src = self.libvirt.VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_LEASE
                for iface in dom.interfaceAddresses(src).values():
                    for addr in iface.get("addrs") or []:
                        if addr["type"] == self.libvirt.VIR_IP_ADDR_TYPE_IPV4:  # skip IPv6
                            ip = addr["addr"]
            except self.libvirt.libvirtError:
                pass   #leave ip as None
        running = state == self.libvirt.VIR_DOMAIN_RUNNING
        return {
            "id": dom.UUIDString(), "name": dom.name(),
            #Running + has IP = running, running but no IP yet = still provisioning
            "status": ("running" if ip else "provisioning") if running else "stopped",
            #Template/disk/created_at unknown (these can come from MariaDB later)
            "template_id": "unknown", "vcpus": vcpus, "memory_mb": mem_kb // 1024,
            "disk_gb": 0, "ip_address": ip, "ssh_user": "ubuntu", "created_at": _now(),
        }


#Holds the single hypervisor object once it's created (shared by every request)
_instance = None


def get_hypervisor():
    #Returns shared hyperfisor
    global _instance  
    if _instance is None:
        # Pick the implementation based on the HYPERVISOR setting in config.py
        _instance = LibvirtHypervisor() if config.HYPERVISOR == "libvirt" else FakeHypervisor()
    return _instance
