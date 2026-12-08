# Set up a vPhone JB or Dev guest and connect over SSH

This guide starts with a fresh clone on an Apple Silicon Mac and ends with an SSH login to the guest. The JB example uses a separate 64 GB VM directory and the repository's usbmux SSH helper. Dev uses the same host workflow with a separate VM directory and its own guest identity. JB was the variant tested on the Mac mini.

## 1. Prepare the host and clone the fork

Use a physical Apple Silicon Mac with Homebrew and full Xcode. The installer requires the iOS SDK, which the standalone Command Line Tools package lacks. Open Xcode once to complete its initial setup, then check:

```sh
brew --version
xcrun --sdk iphoneos --show-sdk-path
```

If the SDK check fails, select full Xcode in Xcode → Settings → Locations → Command Line Tools and retry. Check the [tested host and firmware combinations](../README.md#tested-environments) and complete the [host prerequisites](../README.md#prerequisites). If connecting over SSH, handle any macOS Recovery work at the Mac and reconnect after restart.

On the Mac mini, we followed [Option 2 in the README prerequisites](../README.md#prerequisites), using `amfree` after reboot.

Run the remaining host commands on the Mac running vPhone. The examples use `~/Projects`; adjust the paths consistently if your checkout lives elsewhere.

```sh
mkdir -p ~/Projects
cd ~/Projects
git clone --recurse-submodules https://github.com/h2th3k/vphone-4pt.git
cd vphone-4pt
git submodule status
test -f scripts/vphone_usbmux_proxy.py
```

If you already cloned the fork, run `git submodule update --init --recursive` from its root. The last check confirms that your checkout contains the SSH helper.

## 2. Create and install one guest

From the repo root, choose one command. Select a fresh VM directory for a new installation. The virtual disk size applies at creation.

```sh
# JB guest
make setup_machine JB=1 VM_DIR=vm-jb DISK_SIZE=64

# Dev guest, as a separate installation if desired
make setup_machine DEV=1 VM_DIR=vm-dev DISK_SIZE=64
```

The installer prepares the host tools and Python environment, builds the launcher, downloads firmware, creates the guest disk, performs the DFU restore and installs the selected variant. Stay at the terminal for prompts. The first run needs internet access. If a stage fails, check its output and `setup_logs/` before rerunning the installer against that directory.

For a manual restore, follow the [two-terminal workflow](../README.md#manual-setup) and pass the same `VM_DIR` to every VM-specific target. The custom firmware install requires exclusive access to the guest disk, so shut down the DFU guest before that step.

## 3. Finish first boot

The automated installer sends the guest's first-boot shell and Dropbear host-key commands for both JB and Dev. Its final boot check stops the VM after detecting the guest shell prompt. Start the guest normally from the repo root before opening SSH.

For manual provisioning, see **First boot** and **Extra details on SSH to the VMs** in the original `vphone_writeup.md`. The repository README also covers [guest first boot](../README.md#first-boot).

```sh
make boot VM_DIR=vm-jb
# Or, for Dev:
make boot VM_DIR=vm-dev
```

- **JB:** Let first-boot provisioning finish. Sileo and TrollStore are visible milestones, and the installer reports the guest log at `/var/log/vphone_jb_setup.log`. The tested SSH route uses Dropbear on guest port `22222` as `root`. The README also documents an OpenSSH alternative via Sileo on guest port `22` as `mobile`.
- **Dev:** The automated installer handles the console provisioning step. If you installed manually, follow the [Dev console steps](../README.md#first-boot) to initialize the shell and generate guest Dropbear host keys, then boot again. For SSH, use guest port `22222` as `root`.

## 4. Add an SSH alias on the host

Leave the VM running. In a second host terminal, from the repo root, list the guests visible to usbmuxd.

```sh
.venv/bin/python3 -m pymobiledevice3 usbmux list
sed -n '/^UDID=/p' vm-jb/udid-prediction.txt
```

Confirm the UDID in the list before using it. For Dev, read `vm-dev/udid-prediction.txt`. If the prediction file is unavailable, boot only the intended guest, disconnect any physical iPhones, and identify the guest in the usbmux list.

Add this entry to the Mac host's `~/.ssh/config`. Replace both checkout paths with real absolute paths and replace `GUEST_UDID` with the exact guest UDID. Keep the `ProxyCommand` on one line.

```sshconfig
Host vphone-jb
    HostName vphone-jb
    User root
    ProxyCommand /absolute/path/to/vphone-4pt/.venv/bin/python3 /absolute/path/to/vphone-4pt/scripts/vphone_usbmux_proxy.py --udid GUEST_UDID --port 22222
    IdentityFile ~/.ssh/vphone_jb_ed25519
    IdentitiesOnly yes
    StrictHostKeyChecking ask
```

For Dev, use `vphone-dev` in both name fields, the Dev UDID, and a separate identity file such as `~/.ssh/vphone_dev_ed25519`. For the JB OpenSSH alternative, set `User mobile` and set the **helper's** `--port` to `22`. With this approach SSH starts the helper per connection.

## 5. Verify SSH and enable key-based login

From the host, connect using the guest account's provisioned password. On the first connection, compare the displayed host-key fingerprint with the guest's host key through its console or another trusted provisioning channel before accepting it. Keep host-key checking enabled.

```sh
ssh vphone-jb
```

Once the password login works, exit the guest shell. If you have no key for this guest yet, create one on the host and install only its public key.

```sh
ssh-keygen -t ed25519 -f ~/.ssh/vphone_jb_ed25519
ssh-copy-id -i ~/.ssh/vphone_jb_ed25519.pub vphone-jb
ssh -o BatchMode=yes vphone-jb 'id -un'
```

The last command should print `root` for Dropbear or `mobile` for the JB OpenSSH alternative. For Dev, substitute its alias and key path. If `ssh-copy-id` is unavailable or the guest image lacks the shell tools it needs, use the guest console or the existing authenticated session to place the public key in that login account's `~/.ssh/authorized_keys` with directory permissions `700` and file permissions `600`. Keep the private key on the host.

For daily use, boot the existing VM with the same `VM_DIR`, wait for normal boot, and run `ssh vphone-jb` (or `ssh vphone-dev`) on the host.

## SSH troubleshooting

- **Device unavailable:** Check whether the VM is in normal boot and whether its exact UDID appears in the usbmux list.
- **Immediate disconnect:** Check the selected guest port, whether the intended SSH daemon is running, and whether it has host keys. After installing OpenSSH from Sileo, reboot the guest as described in the [README FAQ](../README.md#faq).
- **Permission denied:** Check the login user and use `ssh -v vphone-jb` to see which key SSH offered. Make sure the public key belongs to the intended guest account.
- **Host key changed after rebuilding:** Verify the replacement guest's fingerprint before updating the saved key for that alias.
