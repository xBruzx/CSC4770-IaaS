import io
import os
import shutil
import subprocess
import itertools
import tempfile
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import psutil
import yaml

import config

#Namespace for the info we tag our VMs with inside libvirt 
META_NS = "http://csc4770.local/vm-manager"


class HypervisorError(Exception):
    #Raised when a VM operation fails, comes up in json error on frontend (main.py)
    pass


def _now():
    return datetime.now(timezone.utc)


def _real_host_info():
    #Actual CPU/RAM/disk of the machine running backend
    return {
        #Logical cores which includes hyperthreads
        "cpus": psutil.cpu_count(logical=True) or os.cpu_count() or 1,
        #Totall RAM in bytes converted to MB
        "memory_mb": psutil.virtual_memory().total // (1024 * 1024),
        #Free space on the VM storage drive, bytes to GB, rounded to 1 decimal
        "disk_free_gb": round(shutil.disk_usage(config.VM_STORAGE_PATH).free / 1024**3, 1),
    }

class FakeHypervisor:
    #Simulates virtual machines for frontend development.
    #Added this back so you can test the frontend on a Windows environment

    def __init__(self):
        self._vms = {}
        self._ip_counter = itertools.count(10)

    def host_info(self):
        used_disk = sum(
            vm["disk_gb"] for vm in self._vms.values()
        )

        return {
            "cpus": 8,
            "memory_mb": 16384,
            "disk_free_gb": 200 - used_disk
        }

    def list_vms(self):
        return [
            self._refresh(vm)
            for vm in self._vms.values()
        ]

    def get_vm(self, vm_id):
        vm = self._vms.get(vm_id)

        return self._refresh(vm) if vm else None

    def create_vm(self, name, template, ssh_public_key=None):
        vm_id = str(uuid.uuid4())

        self._vms[vm_id] = {
            "id": vm_id,
            "name": name,
            "status": "provisioning",
            "template_id": template["id"],
            "vcpus": template["vcpus"],
            "memory_mb": template["memory_mb"],
            "disk_gb": template["disk_gb"],
            "ip_address": None,
            "ssh_user": config.SSH_USER,
            "created_at": _now()
        }

        return self._vms[vm_id]

    def destroy_vm(self, vm_id):
        return self._vms.pop(vm_id, None) is not None

    def _refresh(self, vm):
        booted = (
            _now() - vm["created_at"]
        ).total_seconds() >= config.FAKE_BOOT_SECONDS

        if vm["status"] == "provisioning" and booted:
            vm["status"] = "running"

            vm["ip_address"] = (
                f"192.0.2.{next(self._ip_counter)}"
            )

        return vm

class LibvirtHypervisor:
    def __init__(self, uri="qemu:///system"):
        try:
            import libvirt
        except ImportError:
            raise HypervisorError("libvirt-python is not installed here. VMs can only be managed on the Ubuntu host.")
        self.libvirt = libvirt
        #Stop libvirt printing every expected error 
        libvirt.registerErrorHandler(lambda _ctx, _err: None, None)
        #Connect to the hypervisor
        try:
            self.conn = libvirt.open(uri)
        except libvirt.libvirtError as e:
            raise HypervisorError(f"Could not connect to libvirt at {uri}: {e}")

    def host_info(self):
        info = _real_host_info()
        #Returns a list: cpu model, memory MB, cpu count, MHz (*_ swallows what's not needed)
        _model, mem_mb, cpus, *_ = self.conn.getInfo()
        info.update(cpus=cpus, memory_mb=mem_mb)
        return info

    def list_vms(self):
        #Every VM libvirt knows about ("domain" = libvirt's word for VM)
        vms = (self._to_dict(d) for d in self.conn.listAllDomains())
        return [vm for vm in vms if vm is not None]

    def get_vm(self, vm_id):
        dom = self._lookup(vm_id)
        return self._to_dict(dom) if dom else None

    def create_vm(self, name, template, ssh_public_key=None):
        if not ssh_public_key and not config.VM_PASSWORD:
            raise HypervisorError("Can't log in: send an ssh_public_key or set VM_PASSWORD in config.py")

        vm_id = str(uuid.uuid4())
        created_at = _now()
        pool = self._pool()
        disk_name, seed_name = f"{name}.qcow2", f"{name}-seed.iso"

        #Files don't get overwritten
        for vol_name in (disk_name, seed_name):
            if self._find_volume(pool, vol_name):
                raise HypervisorError(
                    f"'{vol_name}' already exists in the '{config.STORAGE_POOL}' storage pool. "
                    f"If it's left over, remove it with: virsh vol-delete {vol_name} --pool {config.STORAGE_POOL}")

        disk_vol = seed_vol = dom = None
        try:
            #Copy-on-write overlay on the base cloud image 
            disk_vol = pool.createXML(self._disk_xml(disk_name, template["disk_gb"]), 0)
            #Cloud-init seed ISO (hostname, login, and installing the guest agent on first boot)
            seed_vol = self._create_seed(pool, seed_name, vm_id, name, ssh_public_key)
            #Register the VM with libvirt, then power it on
            xml = self._domain_xml(vm_id, name, template, disk_vol.path(), seed_vol.path(), created_at)
            dom = self.conn.defineXML(xml)
            dom.create()
        except Exception as e:
            #Something failed partway, so undo whatever this call already made
            self._cleanup(dom, [seed_vol, disk_vol])
            if isinstance(e, HypervisorError):
                raise
            raise HypervisorError(f"Could not create VM '{name}': {e}") from e

        #Starts as "provisioning" and it becomes "running" once IP reported
        return {
            "id": vm_id, "name": name, "status": "provisioning",
            "template_id": template["id"], "vcpus": template["vcpus"],
            "memory_mb": template["memory_mb"], "disk_gb": template["disk_gb"],
            "ip_address": None, "ssh_user": config.SSH_USER, "created_at": created_at,
        }

    def destroy_vm(self, vm_id):
        dom = self._lookup(vm_id)
        #Not found, or not one of ours
        if dom is None or self._read_meta(dom) is None:
            return False
        name = dom.name()
        try:
            if dom.isActive():
                dom.destroy()   
            dom.undefine()      
            #Delete the VM's disk and seed ISO
            pool = self._pool()
            for vol_name in (f"{name}.qcow2", f"{name}-seed.iso"):
                vol = self._find_volume(pool, vol_name)
                if vol:
                    vol.delete(0)
        except self.libvirt.libvirtError as e:
            raise HypervisorError(f"Could not fully remove VM '{name}': {e}") from e
        return True


    def _lookup(self, vm_id):
        try:
            #Looks the VM via UUID
            return self.conn.lookupByUUIDString(vm_id)
        except self.libvirt.libvirtError:
            return None   #raiseserror if UUID doesn't exist

    def _pool(self):
        #Libvirt storage pool for VM_STORAGE_PATH (creates/deletes the files()
        try:
            pool = self.conn.storagePoolLookupByName(config.STORAGE_POOL)
        except self.libvirt.libvirtError:
            raise HypervisorError(
                f"libvirt storage pool '{config.STORAGE_POOL}' not found. Create it on the host with: "
                f"virsh pool-define-as {config.STORAGE_POOL} dir --target {config.VM_STORAGE_PATH} && "
                f"virsh pool-start {config.STORAGE_POOL} && virsh pool-autostart {config.STORAGE_POOL}")
        if not pool.isActive():
            raise HypervisorError(f"Storage pool '{config.STORAGE_POOL}' is not running. Start it with: virsh pool-start {config.STORAGE_POOL}")
        return pool

    def _find_volume(self, pool, vol_name):
        try:
            return pool.storageVolLookupByName(vol_name)
        except self.libvirt.libvirtError:
            return None

    def _cleanup(self, dom, vols):
        #ignore errors so one failed step doesn't hide the original problem
        if dom is not None:
            try:
                if dom.isActive():
                    dom.destroy()
                dom.undefine()
            except self.libvirt.libvirtError:
                pass
        for vol in vols:
            if vol is not None:
                try:
                    vol.delete(0)
                except self.libvirt.libvirtError:
                    pass

    def _disk_xml(self, disk_name, disk_gb):
        #qcow2 disk of disk_gb, backed by the shared base image
        return f"""<volume>
  <name>{disk_name}</name>
  <capacity unit='G'>{disk_gb}</capacity>
  <allocation>0</allocation>
  <target><format type='qcow2'/></target>
  <backingStore>
    <path>{config.BASE_IMAGE_PATH}</path>
    <format type='qcow2'/>
  </backingStore>
</volume>"""

    def _user_data(self, name, ssh_public_key):
        #Cloud-init config the VM reads on its first boot
        user = {
            "name": config.SSH_USER,
            "groups": ["sudo"],
            "shell": "/bin/bash",
            "sudo": "ALL=(ALL) NOPASSWD:ALL",
            "lock_passwd": True,
        }
        if config.VM_PASSWORD:
            user["lock_passwd"] = False
            user["plain_text_passwd"] = config.VM_PASSWORD
        if ssh_public_key:
            user["ssh_authorized_keys"] = [ssh_public_key.strip()]
        cloud_config = {
            "hostname": name,
            "users": [user],
            "ssh_pwauth": bool(config.VM_PASSWORD),
            #the guest agent reports the VM's IP to libvirt (needed because the router, not libvirt, hands out IPs)
            "package_update": True,
            "packages": ["qemu-guest-agent"],
            "runcmd": [["systemctl", "start", "qemu-guest-agent"]],
        }
        return "#cloud-config\n" + yaml.safe_dump(cloud_config, sort_keys=False)

    def _create_seed(self, pool, seed_name, vm_id, name, ssh_public_key):
        if not shutil.which("genisoimage"):
            raise HypervisorError("genisoimage not found. Install it on the host with: sudo dnf install genisoimage (Rocky) / sudo apt install genisoimage (Ubuntu)")
        #Build the ISO in a temp folder, then copy it into the storage pool through libvirt
        with tempfile.TemporaryDirectory() as tmp:
            user_data = os.path.join(tmp, "user-data")
            meta_data = os.path.join(tmp, "meta-data")
            iso_path = os.path.join(tmp, "seed.iso")
            with open(user_data, "w") as f:
                f.write(self._user_data(name, ssh_public_key))
            with open(meta_data, "w") as f:
                f.write(f"instance-id: {vm_id}\nlocal-hostname: {name}\n")
            try:
                subprocess.run(["genisoimage", "-output", iso_path, "-volid", "cidata", "-joliet", "-rock", user_data, meta_data],
                               check=True, capture_output=True, text=True)
            except subprocess.CalledProcessError as e:
                raise HypervisorError(f"genisoimage failed: {e.stderr.strip()}") from e
            with open(iso_path, "rb") as f:
                data = f.read()

        vol = pool.createXML(f"""<volume>
  <name>{seed_name}</name>
  <capacity unit='bytes'>{len(data)}</capacity>
  <target><format type='raw'/></target>
</volume>""", 0)
        try:
            #stream the ISO's bytes into the new volume
            stream = self.conn.newStream(0)
            vol.upload(stream, 0, len(data), 0)
            stream.sendAll(lambda _stream, nbytes, buf: buf.read(nbytes), io.BytesIO(data))
            stream.finish()
        except Exception:
            vol.delete(0)
            raise
        return vol

    def _domain_xml(self, vm_id, name, template, disk_path, seed_path, created_at):
        #start in QEMU/KVM
        return f"""<domain type='kvm'>
  <name>{name}</name>
  <uuid>{vm_id}</uuid>
  <metadata>
    <vmm:vm xmlns:vmm='{META_NS}'>
      <vmm:template>{template["id"]}</vmm:template>
      <vmm:created>{created_at.isoformat()}</vmm:created>
    </vmm:vm>
  </metadata>
  <memory unit='MiB'>{template["memory_mb"]}</memory>
  <vcpu>{template["vcpus"]}</vcpu>
  <os>
    <type arch='x86_64' machine='q35'>hvm</type>
    <boot dev='hd'/>
  </os>
  <features>
    <acpi/>
    <apic/>
  </features>
  <cpu mode='host-passthrough'/>
  <devices>
    <disk type='file' device='disk'>
      <driver name='qemu' type='qcow2'/>
      <source file='{disk_path}'/>
      <target dev='vda' bus='virtio'/>
    </disk>
    <disk type='file' device='cdrom'>
      <driver name='qemu' type='raw'/>
      <source file='{seed_path}'/>
      <target dev='sda' bus='sata'/>
      <readonly/>
    </disk>
    <interface type='bridge'>
      <source bridge='{config.BRIDGE_NAME}'/>
      <model type='virtio'/>
    </interface>
    <channel type='unix'>
      <source mode='bind'/>
      <target type='virtio' name='org.qemu.guest_agent.0'/>
    </channel>
    <serial type='pty'>
      <target port='0'/>
    </serial>
    <console type='pty'>
      <target type='serial' port='0'/>
    </console>
    <rng model='virtio'>
      <backend model='random'>/dev/urandom</backend>
    </rng>
  </devices>
</domain>"""

    def _read_meta(self, dom):
        #metadata tag, None means VM wasn;t created
        try:
            raw = dom.metadata(self.libvirt.VIR_DOMAIN_METADATA_ELEMENT, META_NS, 0)
        except self.libvirt.libvirtError:
            return None
        #tag handed back without its namespace, so match on the plain tag names
        fields = {child.tag.split("}")[-1]: child.text for child in ET.fromstring(raw)}
        created = fields.get("created")
        return {
            "template": fields.get("template") or "unknown",
            "created_at": datetime.fromisoformat(created) if created else _now(),
        }

    def _guest_ip(self, dom):
        try:
            #Ask guest which IPs it has
            src = self.libvirt.VIR_DOMAIN_INTERFACE_ADDRESSES_SRC_AGENT
            ifaces = dom.interfaceAddresses(src, 0)
        except self.libvirt.libvirtError:
            return None   
        for iface_name, iface in ifaces.items():
            if iface_name == "lo":   
                continue
            for addr in iface.get("addrs") or []:
                if addr["type"] == self.libvirt.VIR_IP_ADDR_TYPE_IPV4:  
                    return addr["addr"]
        return None

    def _to_dict(self, dom):
        meta = self._read_meta(dom)
        if meta is None:
            return None
        #returns state, max memory KB, memory KB, vCPU count, and CPU time
        state, _max_mem_kb, mem_kb, vcpus, _cpu_time = dom.info()
        running = state == self.libvirt.VIR_DOMAIN_RUNNING
        ip = self._guest_ip(dom) if running else None
        template = config.TEMPLATES.get(meta["template"], {})
        return {
            "id": dom.UUIDString(), "name": dom.name(),
            #Running + has IP = running, running but no IP yet = still provisioning
            "status": ("running" if ip else "provisioning") if running else "stopped",
            "template_id": meta["template"], "vcpus": vcpus, "memory_mb": mem_kb // 1024,
            "disk_gb": template.get("disk_gb", 0), "ip_address": ip,
            "ssh_user": config.SSH_USER, "created_at": meta["created_at"],
        }


#Holds single hypervisor object once it's created (shared by every request)
_instance = None


def get_hypervisor():
    #Returns shared hyperfisor
    global _instance   
    if _instance is None:

        if config.HYPERVISOR == "fake":
            _instance = FakeHypervisor()

        elif config.HYPERVISOR == "libvirt":
            _instance = LibvirtHypervisor()

        else:
            raise HypervisorError(f"Unknown hypervisor: {config.HYPERVISOR}")

    return _instance
