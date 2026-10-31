from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query
import config                                  
from schemas import VM, Capacity, Template, VMCreate  
from services.capacity import compute_capacity  
from services.hypervisor import get_hypervisor  

#Every route in file automatically gets "/api" in front of its path
router = APIRouter(prefix="/api")
#Statuses that count as "using resources" for capacity purposes
ACTIVE = {"provisioning", "running"}


def _with_ssh(vm):
    #make a copy so hypervisor's stored data isn't modified
    vm = dict(vm)  
    #"ssh ubuntu@192.168.122.10", or None if there's no IP yet
    vm["ssh_command"] = f"ssh {vm['ssh_user']}@{vm['ip_address']}" if vm.get("ip_address") else None
    return vm


# GET /api/health, checks on backend
@router.get("/health")
def health():
    # Returning a dict = FastAPI turns it into JSON automatically
    return {"status": "ok", "hypervisor": config.HYPERVISOR}


# GET /api/templates, list of VM sizes the user can pick
# response_model makes FastAPI validate/shape the output as a list of Template
@router.get("/templates", response_model=List[Template])
def list_templates():
    # config.TEMPLATES is a dict; .values() gives just the template entries
    return list(config.TEMPLATES.values())


# GET /api/vms, every VM, with its status, IP and ssh command
@router.get("/vms", response_model=List[VM])
def list_vms():
    # Ask the hypervisor for all VMs, add ssh_command to each, return the list
    return [_with_ssh(vm) for vm in get_hypervisor().list_vms()]


# GET /api/vms/<some id>, one VM. {vm_id} in the path becomes the vm_id argument.
@router.get("/vms/{vm_id}", response_model=VM)
def get_vm(vm_id: str):
    vm = get_hypervisor().get_vm(vm_id)
    if not vm:
        # No VM with that ID -> send HTTP 404 Not Found with this message
        raise HTTPException(404, "VM not found")
    return _with_ssh(vm)


# POST /api/vms, deploy a new VM.
# status_code=202 means "Accepted: started, but not finished yet" (it still has to boot)
@router.post("/vms", response_model=VM, status_code=202)
def create_vm(body: VMCreate):
    # FastAPI has already parsed and validated the JSON body into `body` (a VMCreate)
    hv = get_hypervisor()

    # Look up the requested size; .get returns None if it doesn't exist
    template = config.TEMPLATES.get(body.template_id)
    if not template:
        raise HTTPException(400, f"Unknown template '{body.template_id}'")  # 400 = bad request

    # Get current VMs once so we can check names and capacity
    existing = hv.list_vms()
    # Reject if another VM already uses this name (409 = conflict)
    if any(vm["name"] == body.name for vm in existing):
        raise HTTPException(409, f"A VM named '{body.name}' already exists")

    # Only VMs that are provisioning/running use up resources
    active = [vm for vm in existing if vm["status"] in ACTIVE]
    #If not even one more VM of this size fits, refuse
    if compute_capacity(hv.host_info(), active, template)["remaining_vms"] < 1:
        raise HTTPException(409, "Host is at capacity")

    try:
        # Actually creates vm, fake: stores it in memory
        vm = hv.create_vm(body.name, template, body.ssh_public_key)
    except NotImplementedError as e:
        #if libvirt implementation isn't finished yet, 501 = "Not Implemented"
        raise HTTPException(501, str(e))
    return _with_ssh(vm)


#DELETE /api/vms/<some id>, terminate (shut down and remove) a VM
@router.delete("/vms/{vm_id}", status_code=202)
def delete_vm(vm_id: str):
    #destroy_vm returns False if the ID didn't exist
    if not get_hypervisor().destroy_vm(vm_id):
        raise HTTPException(404, "VM not found")
    return {"id": vm_id, "status": "terminated"}


#GET /api/host/capacity?template_id=small, active count + how many more fit
@router.get("/host/capacity", response_model=Capacity)
def capacity(template_id: Optional[str] = Query("small")):  
    template = config.TEMPLATES.get(template_id)
    if not template:
        raise HTTPException(400, f"Unknown template '{template_id}'")
    hv = get_hypervisor()
    #Counts only VMs currently using resources
    active = [vm for vm in hv.list_vms() if vm["status"] in ACTIVE]
    #does math in services/capacity.py and returns JSON as result
    return compute_capacity(hv.host_info(), active, template)
