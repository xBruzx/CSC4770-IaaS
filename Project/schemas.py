from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

#only allowed values for a VM's status, everything elese is rejected
VMStatus = Literal["provisioning", "running", "stopped", "terminating", "terminated", "error"]


class Template(BaseModel):
    #One VM size, as returned by GET /api/templates
    id: str         
    name: str       
    vcpus: int       
    memory_mb: int   
    disk_gb: int     


class VMCreate(BaseModel):
    # VM name: 1-32 characters; must start with a lowercase letter or digit
    name: str = Field(min_length=1, max_length=32, pattern=r"^[a-z0-9][a-z0-9-]*$",
                      description="lowercase letters, numbers, dashes")
    # Which size to use; defaults to "small" if the frontend doesn't send one
    template_id: str = "small"
    # Optional public SSH key to put inside the VM (used later with cloud-init)
    ssh_public_key: Optional[str] = None


class VM(BaseModel):
    #Everything the UI needs to show about one VM
    id: str                             
    name: str                           
    status: VMStatus                    
    template_id: str                  
    vcpus: int                          
    memory_mb: int                    
    disk_gb: int                      
    ip_address: Optional[str] = None    
    ssh_user: str = "ubuntu"            
    ssh_command: Optional[str] = None   
    created_at: datetime               


class HostResources(BaseModel):
    #physical machine resources
    cpus: int             
    memory_mb: int        
    disk_free_gb: float   


class Capacity(BaseModel):
    #Returned by GET /api/host/capacity
    active_vms: int              
    max_vms: int                 
    remaining_vms: int           
    template_id: str             
    #which resource runs out first
    limiting_resource: Literal["cpu", "memory", "disk"]
    host: HostResources          
    settings: dict              
