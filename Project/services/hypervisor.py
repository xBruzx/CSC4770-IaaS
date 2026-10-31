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


class FakeHypervisor: 
    """Pretends to run VMs, can be removed after LibvirtHypervisor is fully implemented, this was just 
    here for the sake of getting a general idea of how the project would work
    """

    def __init__(self):
        #All fake vms, stored as vm_id: and vm_dict(wiped every time the server restarts)
        self._vms = {}
        #first VM gets .10, next .11, etc.
        self._ip_counter = itertools.count(10)

    def host_info(self):
        return _real_host_info()  

    def list_vms(self):
        #Update each VM's status (see if it finished booting), then return them all
        return [self._refresh(vm) for vm in self._vms.values()]

    def get_vm(self, vm_id):
        #None if the ID doesn't exist
        vm = self._vms.get(vm_id) 
        #Refresh status if found                 
        return self._refresh(vm) if vm else None   

    def create_vm(self, name, template, ssh_public_key=None):
        vm_id = str(uuid.uuid4())   
        # Store a new VM record. It starts as "provisioning" with no IP yet
        self._vms[vm_id] = {
            "id": vm_id, "name": name, "status": "provisioning",
            # copy the size from the template so the VM remembers its resources
            "template_id": template["id"], "vcpus": template["vcpus"],
            "memory_mb": template["memory_mb"], "disk_gb": template["disk_gb"],
            "ip_address": None, "ssh_user": "ubuntu", "created_at": _now(),
        }
        return self._vms[vm_id]

    def destroy_vm(self, vm_id):
        #pop removes the VM and returns it, or returns None if it wasn't there
        #So this returns True if something was deleted, False if not
        return self._vms.pop(vm_id, None) is not None

    def _refresh(self, vm):
        #Fakes the boot once FAKE_BOOT_SECONDS have passed, mark the VM running
        booted = (_now() - vm["created_at"]).total_seconds() >= config.FAKE_BOOT_SECONDS
        if vm["status"] == "provisioning" and booted:
            vm["status"] = "running"
            # Hand out the next fake IP 
            vm["ip_address"] = f"192.168.122.{next(self._ip_counter)}"
        return vm


class LibvirtHypervisor:
    def __init__(self, uri="qemu:///system"):
        #Imported here (not at the top) so FakeHypervisor works without libvirt installed
        import libvirt
        self.libvirt = libvirt          
        #Connect to the system-wide QEMU hypervisor (I think this is how it gets connected?)
        self.conn = libvirt.open(uri)

    def host_info(self):
        info = _real_host_info()   
        #getInfo() returns a list: cpu model, memory MB, cpu count, MHz
        #The "*_" swallows the rest of the listthat isn't needed
        _model, mem_mb, cpus, *_ = self.conn.getInfo()
        info.update(cpus=cpus, memory_mb=mem_mb)   
        return info

    def list_vms(self):
        #listAllDomains(): every VM libvirt knows about ("domain" = libvirt's word for VM)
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
    global _instance   #change the module-level variable above
    if _instance is None:
        # Pick the implementation based on the HYPERVISOR setting in config.py
        _instance = LibvirtHypervisor() if config.HYPERVISOR == "libvirt" else FakeHypervisor()
    return _instance
