---
description: How to sync and test an Odoo addon on a remote server
---

# Remote Odoo Testing Workflow

This workflow syncs a local Odoo addon to a remote server and runs tests there.

## Prerequisites

1. SSH access to the remote Odoo server (key-based auth recommended)
2. rsync installed on both local and remote machines
3. Odoo installed and configured on the remote server

## Required Information

Before running this workflow, ask the user for:

1. **Remote Server IP/Hostname**: e.g., `192.168.1.100` or `odoo.example.com`
2. **SSH User**: e.g., `odoo` or `ubuntu`
3. **Remote Addons Path**: e.g., `/opt/odoo/custom_addons/`
4. **Odoo Config Path**: e.g., `/etc/odoo/odoo.conf`
5. **Test Database Name**: e.g., `odoo_test`
6. **Module Name**: The name of the addon to test

## Workflow Steps

### Step 1: Gather Remote Server Details

Ask the user:
```
I need the following information for remote testing:

1. Remote server IP or hostname:
2. SSH username:
3. Remote addons path (where to sync the module):
4. Odoo config file path:
5. Test database name:
```

Store these as variables:
- `REMOTE_HOST` (e.g., `192.168.1.100`)
- `SSH_USER` (e.g., `odoo`)
- `REMOTE_ADDONS_PATH` (e.g., `/opt/odoo/custom_addons/`)
- `ODOO_CONF` (e.g., `/etc/odoo/odoo.conf`)
- `TEST_DB` (e.g., `odoo_test`)

### Step 2: Sync Module to Remote Server

// turbo
Run rsync to upload the module:
```bash
rsync -avz --delete \
  /path/to/local/module_name/ \
  ${SSH_USER}@${REMOTE_HOST}:${REMOTE_ADDONS_PATH}/module_name/
```

Example for `purchase_tracking`:
```bash
rsync -avz --delete \
  /Users/ashish/.gemini/antigravity/playground/resonant-chromosphere/purchase_tracking/ \
  odoo@192.168.1.100:/opt/odoo/custom_addons/purchase_tracking/
```

### Step 3: Run Tests on Remote Server (Module Only - Default)

// turbo
SSH into the remote server and run only the module's tests:
```bash
ssh ${SSH_USER}@${REMOTE_HOST} "
  /home/odoo/src/odoo/odoo-bin -c ${ODOO_CONF} -d ${TEST_DB} \
    --test-tags /module_name \
    --stop-after-init \
    2>&1 | tee /tmp/odoo_test_output.log
"
```

Example for `purchase_tracking`:
```bash
ssh odoo@192.168.0.10 "
  /home/odoo/src/odoo/odoo-bin -c /home/odoo/src/odoo-server.conf -d odoo \
    --test-tags /purchase_tracking \
    --stop-after-init \
    2>&1 | tee /tmp/odoo_test_output.log
"
```

> [!NOTE]
> This runs ONLY the module's tests, not all Odoo tests. This is much faster (seconds vs minutes).

### Step 3b: Run Full Tests (Only if explicitly requested)

If user asks for full installation tests with all dependencies:
```bash
ssh ${SSH_USER}@${REMOTE_HOST} "
  /home/odoo/src/odoo/odoo-bin -c ${ODOO_CONF} -d ${TEST_DB} \
    --test-enable --stop-after-init \
    -i module_name \
    2>&1 | tee /tmp/odoo_test_output.log
"
```

### Step 4: Retrieve Test Results

// turbo
Copy the test output back to local machine:
```bash
scp ${SSH_USER}@${REMOTE_HOST}:/tmp/odoo_test_output.log ./test_output.log
```

### Step 5: Analyze Test Results

Read the test output file and look for:
- `FAIL` or `ERROR` keywords for failed tests
- `OK` for passed tests
- Summary line showing total tests run

```bash
grep -E "(FAIL|ERROR|OK|Ran [0-9]+ test)" test_output.log
```

## Quick Reference Commands

### Full sync and test (one-liner)
```bash
rsync -avz --delete ./purchase_tracking/ user@host:/path/addons/purchase_tracking/ && \
ssh user@host "cd /opt/odoo && ./odoo-bin -c /etc/odoo/odoo.conf -d testdb --test-enable --stop-after-init -i purchase_tracking"
```

### Run specific test file
```bash
ssh user@host "
  cd /opt/odoo && \
  ./odoo-bin -c /etc/odoo/odoo.conf -d testdb \
    --test-enable --stop-after-init \
    --test-file /path/addons/purchase_tracking/tests/test_po_integration.py
"
```

### Update existing module and run tests
```bash
ssh user@host "
  cd /opt/odoo && \
  ./odoo-bin -c /etc/odoo/odoo.conf -d testdb \
    --test-enable --stop-after-init \
    -u purchase_tracking
"
```

## Troubleshooting

### SSH Connection Issues
- Verify SSH key is added: `ssh-add -l`
- Test connection: `ssh user@host "echo connected"`
- Check firewall allows SSH (port 22)

### rsync Permissions
- Ensure remote user has write access to addons path
- Use `sudo` if needed: `rsync ... --rsync-path="sudo rsync"`

### Test Database Issues
- Create test DB if missing: `createdb -U odoo testdb`
- Ensure base modules installed: `-i base` first time

### Module Not Found
- Update addons path in odoo.conf to include remote addons directory
- Restart Odoo: `sudo systemctl restart odoo`
