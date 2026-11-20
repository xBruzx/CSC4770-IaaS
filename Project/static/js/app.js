//sends a request to backend, checks if the vm is available and if the host has enough resources the VM can be created.
async function activateVM(vmId) {
    const vmName = `vm-${vmId}`;

    try {
        const response = await fetch("/api/vms", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                name: vmName,
                template_id: "small"
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(
                typeof error.detail === "string"
                    ? error.detail
                    : "Failed to create VM"
            );
        }

        const vm = await response.json();

        console.log("VM created:", vm);

        await initializeVMs();

    } catch (error) {
        console.error("VM activation failed:", error);
        alert(error.message);
    }
}

//calls the current list of VMs from the backend
async function fetchVMs() {
    try {
        const response = await fetch("/api/vms");

        if (!response.ok) {
            throw new Error("Failed to fetch VMs");
        }

        const vms = await response.json();

        console.log("Current VMs:", vms);

        return vms;

    } catch (error) {
        console.error("Error fetching VMs:", error);
        return [];
    }
}

function updateVMPanel(slot, vm) {
    document.getElementById(`vm${slot}-status`).textContent =
        `Status: ${vm.status}`;

    document.getElementById(`vm${slot}-name`).textContent =
        vm.name;

    document.getElementById(`vm${slot}-ip`).textContent =
        vm.ip_address || "Pending...";

    document.getElementById(`vm${slot}-cpu`).textContent =
        `${vm.vcpus} vCPU`;

    document.getElementById(`vm${slot}-ram`).textContent =
        `${vm.memory_mb} MB`;

    document.getElementById(`vm${slot}-view`).hidden =
        vm.status !== "running";

    document.getElementById(`vm${slot}-activate`).hidden = true;
    document.getElementById(`vm${slot}-delete`).hidden = false;
}

async function initializeVMs() {
    const vms = await fetchVMs();

    // Update active VM counter
    updateVMCount(vms);

    // Update VM panels
    for (let slot = 1; slot <= 2; slot++) {

        const vm = vms.find(
            vm => vm.name === `vm-${slot}`
        );

        if (vm) {
            updateVMPanel(slot, vm);
        } else {
            resetVMPanel(slot);
        }
    }
}

document.addEventListener("DOMContentLoaded", initializeVMs);

async function deleteVM(slot) {
    const vms = await fetchVMs();
    const vm = vms.find(vm => vm.name === `vm-${slot}`);

    if (!vm) {
        alert("No VM found in this slot.");
        return;
    }

    if (!confirm(`Terminate ${vm.name}?`)) {
        return;
    }

    try {
        const response = await fetch(`/api/vms/${vm.id}`, {
            method: "DELETE"
        });

        if (!response.ok) {
            throw new Error("Failed to delete VM");
        }

        await initializeVMs();

    } catch (error) {
        console.error(error);
        alert(error.message);
    }
}

function resetVMPanel(slot) {
    document.getElementById(`vm${slot}-status`).textContent =
        "Status: Inactive";

    document.getElementById(`vm${slot}-name`).textContent =
        "None";

    document.getElementById(`vm${slot}-ip`).textContent =
        "N/A";

    document.getElementById(`vm${slot}-cpu`).textContent =
        "N/A";

    document.getElementById(`vm${slot}-ram`).textContent =
        "N/A";

    document.getElementById(`vm${slot}-view`).hidden = true;
    document.getElementById(`vm${slot}-activate`).hidden = false;
    document.getElementById(`vm${slot}-delete`).hidden = true;
}

function updateVMCount(vms) {
    const activeVMs = vms.filter(vm =>
        vm.status === "running" ||
        vm.status === "provisioning"
    );

    document.getElementById("vm-count").textContent =
        `ACTIVE VMS: ${activeVMs.length} / 2`;
}


async function viewVM(slot) {
    try {
        const response = await fetch("/api/vms");

        if (!response.ok) {
            throw new Error("Unable to retrieve VMs");
        }

        const vms = await response.json();

        const vm = vms.find(
            vm => vm.name === `vm-${slot}`
        );

        if (!vm) {
            alert("VM not found.");
            return;
        }

        document.getElementById("viewer-title").textContent =
            `Console: ${vm.name}`;

        document.getElementById("viewer-status").textContent =
            `Status: ${vm.status}`;

        document.getElementById("viewer-ip").textContent =
            `IP: ${vm.ip_address || "Pending"}`;

        document.getElementById("viewer-ssh").textContent =
            `SSH: ${vm.ssh_command || "Not available"}`;

        document.getElementById("vm-viewer").hidden = false;

    } catch (error) {
        console.error("Error opening VM viewer:", error);
        alert(error.message);
    }
}

function closeVMViewer() {
    document.getElementById("vm-viewer").hidden = true;
}


document.addEventListener("DOMContentLoaded", () => {
    initializeVMs();

    // Refresh VM information every 3 seconds
    setInterval(initializeVMs, 3000);
});