//sends a request to backend, checks if the vm is available and if the host has enough resources the VM can be created.
async function activateVM(vmId) {
    const vmName = `vm-${vmId}`;

    const templateId = document.getElementById(`vm${vmId}-template`).value;

    try {
        const response = await fetch("/api/vms", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                name: vmName,
                template_id: templateId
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
    const response = await fetch("/api/vms");

    if (!response.ok) {
        const error = await response.json().catch(() => ({}));

        throw new Error(
            typeof error.detail === "string"
                ? error.detail
                : `Backend error: ${response.status}`
        );
    }

    return await response.json();
}

function updateVMPanel(slot, vm) {
    document.getElementById(`vm${slot}-status`).textContent =
        `Status: ${vm.status}`;

    document.getElementById(`vm${slot}-config`).hidden = true;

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

        const statusColors = {
    provisioning: "#eab308",
    running: "#00ff99",
    stopped: "#f97316",
    terminating: "#f97316",
    terminated: "#94a3b8",
    error: "#ff5555"
};

document.getElementById(`vm${slot}-status`).style.color =
    statusColors[vm.status] || "#94a3b8";
}

async function initializeVMs() {
    const connectionStatus =
        document.getElementById("connection-status");

    try {
        const vms = await fetchVMs();

        connectionStatus.textContent = "BACKEND: CONNECTED";
        connectionStatus.style.color = "#00ff99";

        updateVMCount(vms);

        for (let slot = 1; slot <= 2; slot++) {
            const vm = vms.find(
                vm => vm.name === `vm-${slot}`
            );

            if (vm) {
                updateVMPanel(slot, vm);
            } else {
                resetVMPanel(slot);
            }

            document.getElementById(
                `vm${slot}-activate`
            ).disabled = false;
        }

    } catch (error) {
        console.error("Backend connection failed:", error);

        connectionStatus.textContent =
            `BACKEND: ${error.message}`;

        connectionStatus.style.color = "#ff5555";

        document.getElementById("vm-count").textContent =
            "ACTIVE VMS: UNKNOWN";

        for (let slot = 1; slot <= 2; slot++) {
            document.getElementById(
                `vm${slot}-activate`
            ).disabled = true;
        }
    }
}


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
    document.getElementById(`vm${slot}-status`).style.color =
    "#94a3b8";

    document.getElementById(`vm${slot}-config`).hidden = false;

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

    updateHostResources();
    setInterval(updateHostResources, 10000);
});

async function updateHostResources() {
    try {
        const response = await fetch(
            "/api/host/capacity?template_id=small"
        );

        if (!response.ok) {
            throw new Error("Unable to retrieve host resources");
        }

        const data = await response.json();

        document.getElementById("host-cpu").textContent =
            `${data.host.cpus} logical CPUs`;

        document.getElementById("host-memory").textContent =
            `${(data.host.memory_mb / 1024).toFixed(1)} GB`;

        document.getElementById("host-disk").textContent =
            `${data.host.disk_free_gb} GB`;

        document.getElementById("host-capacity").textContent =
            `${data.remaining_vms} more small VMs`;

    } catch (error) {
        console.error(error);

        for (const id of [
            "host-cpu",
            "host-memory",
            "host-disk",
            "host-capacity"
        ]) {
            document.getElementById(id).textContent = "Unavailable";
        }
    }
}