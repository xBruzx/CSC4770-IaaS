const pendingSlots = new Set();

function showLoading(slot, message) {
    document.getElementById(`vm${slot}-loading`).hidden = false;

    document.getElementById(`vm${slot}-loading-text`).textContent = message;
}

function hideLoading(slot) {
    document.getElementById(`vm${slot}-loading`).hidden = true;
}

//sends a request to backend, checks if the vm is available and if the host has enough resources the VM can be created.
async function activateVM(vmId) {
    const vmName = `vm-${vmId}`;

    const templateId = document.getElementById(`vm${vmId}-template`).value;

    if (!templateId) {
        alert("Please select an available VM template.");
        return;
    }

    // Retrieve the SSH public key
    const sshPublicKey = document.getElementById(`vm${vmId}-ssh-key`).value.trim();

    // Validate before submitting
    if (!updateSSHValidation(vmId)) {
        alert("Please enter a valid SSH public key.");
        return;
    }

    // Prevent duplicate activation requests
    if (pendingSlots.has(vmId)) {
        return;
    }

    pendingSlots.add(vmId);

    const activateButton = document.getElementById(
        `vm${vmId}-activate`
    );

    activateButton.disabled = true;
    activateButton.textContent = "Activating...";

    document.getElementById(`vm${vmId}-status`).textContent = "Status: Creating VM";

    document.getElementById(`vm${vmId}-status`).style.color = "#eab308";

    showLoading(vmId, "Creating virtual machine...");

    try {
        const response = await fetch("/api/vms", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({name: vmName, template_id: templateId, ssh_public_key: sshPublicKey || null})
        });

        if (!response.ok) {
            const error = await response.json()
                .catch(() => ({}));

            throw new Error(
                typeof error.detail === "string"
                    ? error.detail
                    : "Failed to create VM"
            );
        }

        const vm = await response.json();

        console.log("VM created:", vm);

        updateVMPanel(vmId, vm);

    } catch (error) {
        console.error("VM activation failed:", error);
        alert(error.message);

        resetVMPanel(vmId);

    } finally {
        pendingSlots.delete(vmId);

        activateButton.textContent =
            `Activate VM ${vmId}`;

        await initializeVMs();
        await updateHostResources();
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

async function copySSHCommand(slot) {

    const command = document.getElementById(`vm${slot}-ssh-command`).textContent.trim();

    const button = document.getElementById(`vm${slot}-copy-ssh`);

    const feedback = document.getElementById(`vm${slot}-copy-feedback`);

    if (!command || command === "N/A") {
        return;
    }

    try {

        await navigator.clipboard.writeText(command);

        button.textContent = "Copied!";
        feedback.textContent = "SSH command copied.";
        feedback.style.color = "#00ff99";

    } catch (error) {

        console.error("Clipboard error:", error);

        feedback.textContent =
            "Unable to copy. Please copy manually.";

        feedback.style.color = "#ff5555";
    }

    setTimeout(() => {

        button.textContent = "Copy SSH Command";
        feedback.textContent = "";

    }, 2000);
}

function updateSSHConnection(slot, vm) {

    const container = document.getElementById(`vm${slot}-ssh-connection`);

    const command = document.getElementById(`vm${slot}-ssh-command`);

    // Check if the VM is ready for SSH
    if (
        vm.status !== "running" ||
        !vm.ip_address ||
        !vm.ssh_command
    ) {
        container.hidden = true;
        command.textContent = "N/A";

        return;
    }

    // Display the command provided by the backend
    command.textContent = vm.ssh_command;

    container.hidden = false;
}

function updateVMPanel(slot, vm) {
    document.getElementById(`vm${slot}-status`).textContent = `Status: ${vm.status}`;

    //Updates the config and keeps it hidden
    document.getElementById(`vm${slot}-config`).hidden = true;

    //Updates the vm's age (only in increments of 3 cause thats how often the listener checks in)
    document.getElementById(`vm${slot}-age`).textContent =`Age: ${formatUptime(vm.created_at)}`;

    //Updates the vm name
    document.getElementById(`vm${slot}-name`).textContent = vm.name;

    //Updates the IP
    document.getElementById(`vm${slot}-ip`).textContent = vm.ip_address || "Pending...";

    //Updates the # of vCPU's
    document.getElementById(`vm${slot}-cpu`).textContent = `${vm.vcpus} vCPU`;

    //Updates the ram visual
    document.getElementById(`vm${slot}-ram`).textContent = `${vm.memory_mb} MB`;

    // Display allocated disk size
    document.getElementById(`vm${slot}-disk`).textContent = `Disk: ${vm.disk_gb ?? "N/A"}${vm.disk_gb != null ? " GB" : ""}`;

    // Display the selected VM template
    document.getElementById(`vm${slot}-template-info`).textContent = `Template: ${vm.template_id || "N/A"}`;

    // Display VM creation time
    document.getElementById(`vm${slot}-created`).textContent = `Created: ${formatDateTime(vm.created_at)}`;

    document.getElementById(`vm${slot}-view`).hidden = vm.status !== "running" || !vm.ip_address;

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

    if (vm.status === "provisioning") {

        showLoading(slot, "Waiting for VM to boot...");

    } else if (vm.status === "terminating") {

        showLoading(slot, "Removing virtual machine...");

        document.getElementById(`vm${slot}-ssh-connection`).hidden = true;

    } else if (vm.status === "running" && !vm.ip_address) {

        showLoading(slot, "Waiting for IP address...");

    } else {

        hideLoading(slot);
    }

    document.getElementById(`vm${slot}-delete`).disabled = vm.status === "terminating";

    document.getElementById(`vm${slot}-status`).style.color = statusColors[vm.status] || "#94a3b8";

    updateSSHConnection(slot, vm)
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

            if (pendingSlots.has(slot)) {
            continue;
            }

            const vm = vms.find(
                vm => vm.name === `vm-${slot}`
            );

            if (vm) {
                updateVMPanel(slot, vm);
            } else {
                resetVMPanel(slot);
            }

            const templateSelect = document.getElementById(`vm${slot}-template`);
            document.getElementById(`vm${slot}-activate`).disabled = Boolean(vm) || templateSelect.disabled || !templateSelect.value}

    } catch (error) {
        console.error("Backend connection failed:", error);

        connectionStatus.textContent =
            `BACKEND: ${error.message}`;

        connectionStatus.style.color = "#ff5555";

        document.getElementById("vm-count").textContent =
            "ACTIVE VMS: UNKNOWN";

        for (let slot = 1; slot <= 2; slot++) {
            document.getElementById(`vm${slot}-activate`).disabled = true;
        }
    }
}


async function deleteVM(slot) {

    if (pendingSlots.has(slot)) {
        return;
    }

    try {
        const vms = await fetchVMs();

        const vm = vms.find(
            vm => vm.name === `vm-${slot}`
        );

        if (!vm) {
            alert("No VM found in this slot.");
            return;
        }

        if (!confirm(
            `Terminate ${vm.name}?\n` +
            "All data stored on this VM may be permanently deleted."
        )) {
            return;
        }

        pendingSlots.add(slot);

        document.getElementById(`vm${slot}-delete`).disabled = true;

        document.getElementById(`vm${slot}-view`).hidden = true;

        document.getElementById(`vm${slot}-status`).textContent = "Status: Terminating";

        document.getElementById(`vm${slot}-status`).style.color = "#f97316";

        showLoading(slot, "Removing virtual machine...");

        const response = await fetch(
            `/api/vms/${vm.id}`,
            {
                method: "DELETE"
            }
        );

        if (!response.ok) {
            const error = await response.json()
                .catch(() => ({}));

            throw new Error(
                typeof error.detail === "string"
                    ? error.detail
                    : "Failed to delete VM"
            );
        }

    } catch (error) {
        console.error(error);
        alert(error.message);

    } finally {
        pendingSlots.delete(slot);

        await initializeVMs();
        await updateHostResources();
    }
}

function resetVMPanel(slot) {
    document.getElementById(`vm${slot}-status`).textContent ="Status: Inactive";

    document.getElementById(`vm${slot}-status`).style.color ="#94a3b8";

    document.getElementById(`vm${slot}-age`).textContent = "Age: N/A";

    document.getElementById(`vm${slot}-config`).hidden = false;

    document.getElementById(`vm${slot}-name`).textContent ="None";

    document.getElementById(`vm${slot}-ip`).textContent ="N/A";

    document.getElementById(`vm${slot}-cpu`).textContent ="N/A";

    document.getElementById(`vm${slot}-ram`).textContent ="N/A";

    document.getElementById(`vm${slot}-disk`).textContent = "Disk: N/A";

    document.getElementById(`vm${slot}-template-info`).textContent = "Template: N/A";

    document.getElementById(`vm${slot}-created`).textContent = "Created: N/A";

    document.getElementById(`vm${slot}-view`).hidden = true;

    document.getElementById(`vm${slot}-activate`).hidden = false;

    document.getElementById(`vm${slot}-delete`).hidden = true;

    hideLoading(slot);

    document.getElementById(`vm${slot}-activate`).textContent = `Activate VM ${slot}`;

    document.getElementById(`vm${slot}-delete`).disabled = false;

    // Reset SSH connection information

    document.getElementById(`vm${slot}-ssh-connection`).hidden = true;

    document.getElementById(`vm${slot}-ssh-command`).textContent = "N/A";

    document.getElementById(`vm${slot}-copy-feedback`).textContent = "";

    document.getElementById(`vm${slot}-copy-ssh`).textContent = "Copy SSH Command";
}


function updateVMCount(vms) {

    const activeVMs = vms.filter(vm => vm.status === "running" || vm.status === "provisioning");

    document.getElementById("vm-count").textContent = `ACTIVE VMS: ${activeVMs.length}`;
}

async function viewVM(slot) {

    try {

        const vms = await fetchVMs();

        const vm = vms.find(
            vm => vm.name === `vm-${slot}`
        );

        if (!vm) {
            alert("VM not found.");
            return;
        }

        // VM name
        document.getElementById(
            "viewer-title"
        ).textContent = `VM Details: ${vm.name}`;

        // VM status
        document.getElementById(
            "viewer-status"
        ).textContent = vm.status;

        // IP address
        document.getElementById(
            "viewer-ip"
        ).textContent = vm.ip_address || "Pending";

        // Template
        document.getElementById(
            "viewer-template"
        ).textContent = vm.template_id || "N/A";

        // CPU
        document.getElementById(
            "viewer-cpu"
        ).textContent = `${vm.vcpus} vCPU`;

        // Memory
        document.getElementById(
            "viewer-memory"
        ).textContent = `${vm.memory_mb} MB`;

        // Disk
        document.getElementById(
            "viewer-disk"
        ).textContent = `${vm.disk_gb} GB`;

        // SSH connection
        document.getElementById(
            "viewer-ssh"
        ).textContent = vm.ssh_command || "Not available";

        // Disable copy button if SSH is unavailable
        document.getElementById(
            "viewer-copy-ssh"
        ).disabled =
            vm.status !== "running" ||
            !vm.ip_address ||
            !vm.ssh_command;

        // Reset copy feedback
        document.getElementById(
            "viewer-copy-feedback"
        ).textContent = "";

        document.getElementById(
            "viewer-copy-ssh"
        ).textContent = "Copy SSH Command";

        // Display viewer
        document.getElementById(
            "vm-viewer"
        ).hidden = false;

    } catch (error) {

        console.error(
            "Error opening VM viewer:",
            error
        );

        alert(error.message);
    }
}

async function copyViewerSSH() {

    const command = document.getElementById(
        "viewer-ssh"
    ).textContent.trim();

    const button = document.getElementById(
        "viewer-copy-ssh"
    );

    const feedback = document.getElementById(
        "viewer-copy-feedback"
    );

    if (
        button.disabled ||
        !command ||
        command === "N/A" ||
        command === "Not available"
    ) {
        return;
    }

    try {

        await navigator.clipboard.writeText(command);

        button.textContent = "Copied!";

        feedback.textContent =
            "SSH command copied.";

        feedback.style.color = "#00ff99";

    } catch (error) {

        console.error("Clipboard error:", error);

        feedback.textContent =
            "Unable to copy. Please copy manually.";

        feedback.style.color = "#ff5555";
    }

    setTimeout(() => {

        button.textContent = "Copy SSH Command";

        feedback.textContent = "";

    }, 2000);
}

function closeVMViewer() {

    const viewer = document.getElementById("vm-viewer");

    viewer.hidden = true;
}


document.addEventListener("DOMContentLoaded", async () => {

    // Retrieve available VM templates
    await loadTemplates();

    // Retrieve existing VMs
    initializeVMs();

    // Refresh VM information every 3 seconds
    setInterval(initializeVMs, 3000);

    // Retrieve host resources
    updateHostResources();

    // Refresh host resources every 10 seconds
    setInterval(updateHostResources, 10000);

    for (const slot of [1, 2]) {

    document.getElementById(`vm${slot}-ssh-key`).addEventListener("input", () => {
        updateSSHValidation(slot);
    });
}

});

async function updateHostResources() {

    try {

        // Retrieve both template capacities
        const [small, medium] = await Promise.all([
            fetchCapacity("small"),
            fetchCapacity("medium")
        ]);

        // Update host hardware information
        document.getElementById("host-cpu").textContent =
            `${small.host.cpus} logical CPUs`;

        document.getElementById("host-memory").textContent =
            `${(small.host.memory_mb / 1024).toFixed(1)} GB`;

        document.getElementById("host-disk").textContent =
            `${small.host.disk_free_gb} GB`;

        // Update both capacity cards
        updateCapacityCard("small", small);

        updateCapacityCard("medium", medium);

    } catch (error) {

        console.error(
            "Unable to update host resources:",
            error
        );

        for (const id of [

            "host-cpu",
            "host-memory",
            "host-disk",

            "small-max",
            "small-remaining",

            "medium-max",
            "medium-remaining"

        ]) {

            document.getElementById(id).textContent =
                "Unavailable";
        }

        for (const template of ["small", "medium"]) {

            document.getElementById(
                `${template}-capacity-fill`
            ).style.width = "0%";

            document.getElementById(
                `${template}-limiting`
            ).textContent = "Limiting resource: N/A";
        }
    }
}

async function fetchTemplates() {
    const response = await fetch("/api/templates");

    if (!response.ok) {
        throw new Error(
            `Unable to retrieve templates: ${response.status}`
        );
    }

    return await response.json();
}

async function loadTemplates() {
    try {
        const templates = await fetchTemplates();

        for (const slot of [1, 2]) {

            const select = document.getElementById(
                `vm${slot}-template`
            );

            // Remove existing dropdown options
            select.innerHTML = "";

            for (const template of templates) {

                const option = document.createElement("option");

                option.value = template.id;

                option.textContent =
                    `${template.name} - ` +
                    `${template.vcpus} CPU, ` +
                    `${template.memory_mb / 1024} GB RAM, ` +
                    `${template.disk_gb} GB Disk`;

                select.appendChild(option);
            }

            select.disabled = templates.length === 0;
        }

    } catch (error) {
        console.error("Error loading templates:", error);

        for (const slot of [1, 2]) {

            const select = document.getElementById(
                `vm${slot}-template`
            );

            select.innerHTML =
                '<option value="">Templates unavailable</option>';

            select.disabled = true;
        }
    }
}

function formatDateTime(timestamp) {
    if (!timestamp) {
        return "N/A";
    }

    const date = new Date(timestamp);

    if (Number.isNaN(date.getTime())) {
        return "N/A";
    }

    return date.toLocaleString("en-US", {
        year: "numeric",
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        hour12: true
    });
}

function formatUptime(timestamp) {
    if (!timestamp) {
        return "N/A";
    }

    const created = new Date(timestamp).getTime();

    if (!Number.isFinite(created)) {
        return "N/A";
    }

    const elapsed = Math.max(
        0,
        Math.floor((Date.now() - created) / 1000)
    );

    const days = Math.floor(elapsed / 86400);
    const hours = Math.floor((elapsed % 86400) / 3600);
    const minutes = Math.floor((elapsed % 3600) / 60);
    const seconds = elapsed % 60;

    if (days > 0) {
        return `${days}d ${hours}h ${minutes}m`;
    }

    if (hours > 0) {
        return `${hours}h ${minutes}m`;
    }

    return `${minutes}m ${seconds}s`;
}

function validateSSHKey(key) {

    key = key.trim();

    // SSH public keys are optional
    if (key === "") {
        return true;
    }

    // Reject private keys and multiline input
    if (key.includes("PRIVATE KEY") || /[\r\n]/.test(key)) {
        return false;
    }

    const pattern =
        /^(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(256|384|521))\s+[A-Za-z0-9+/]+={0,2}(?:\s+.*)?$/;

    return pattern.test(key);
}

function updateSSHValidation(slot) {

    const input = document.getElementById(
        `vm${slot}-ssh-key`
    );

    const error = document.getElementById(
        `vm${slot}-ssh-error`
    );

    const key = input.value.trim();

    input.classList.remove("valid", "invalid");

    if (key === "") {
        error.textContent = "";
        return true;
    }

    if (!validateSSHKey(key)) {

        input.classList.add("invalid");

        error.textContent =
            "Please enter a valid SSH public key.";

        return false;
    }

    input.classList.add("valid");
    error.textContent = "";

    return true;
}

async function fetchCapacity(templateId) {

    const response = await fetch(
        `/api/host/capacity?template_id=${encodeURIComponent(templateId)}`
    );

    if (!response.ok) {

        throw new Error(
            `Unable to retrieve ${templateId} VM capacity`
        );
    }

    return await response.json();
}

function updateCapacityCard(templateId, data) {

    document.getElementById(`${templateId}-max`).textContent = data.max_vms;

    document.getElementById(`${templateId}-remaining`).textContent = data.remaining_vms;

    document.getElementById(`${templateId}-limiting`).textContent = `Limiting resource: ${data.limiting_resource}`;

    const percentage = data.max_vms > 0
        ? (data.remaining_vms / data.max_vms) * 100
        : 0;

    const fill = document.getElementById(`${templateId}-capacity-fill`);

    fill.style.width = `${Math.min(100, Math.max(0, percentage))}%`;

    if (data.remaining_vms === 0) {

        fill.style.backgroundColor = "#ff5555";

    } else if (percentage <= 25) {

        fill.style.backgroundColor = "#eab308";

    } else {

        fill.style.backgroundColor = "#00ff99";
    }
}