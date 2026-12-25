# Put the portal on a server of its own

**Trial only.** This puts the trial portal on a rented server so that other people can open it when your computer is off. It holds made-up data and the public or made-up documents only. Never load bank data into it. The portal's own banner says the same.

Written for: someone with a laptop and VS Code, and no server yet. You need about an hour, a card for the server bill (about $5 to $7 a month), and nobody else.

## What you get

- The portal at `https://SERVER-IP`, running all the time, with HTTPS.
- One named account for each person you invite. The shared trial password is **not** used on the server.
- Your current portal data (items, approvals, comments, results) copied across once.
- A database dump every 24 hours on the server, kept for 14 days.

Left out: the assistant, Airflow and the spike database. The **Check results** page shows the results from the last run on your computer, and does not update on the server.

## 1. Rent the server

At a provider such as DigitalOcean or Hetzner, create a server with:

- **Ubuntu 24.04**, **2 GB of memory** or more, 25 GB of disk or more;
- your **SSH key** (see below), so you sign in without a password;
- note its **IP address**. It stays the same while the server exists.

To make an SSH key on your computer, if you have none:

```sh
ssh-keygen -t ed25519
cat ~/.ssh/id_ed25519.pub     # paste this into the provider's "SSH keys" box
```

Test it: `ssh root@SERVER-IP`. Type `exit` to leave. (Below, `root@SERVER-IP` is what you use. If the provider made another user, use that name.)

## 2. Set up the server, once

In VS Code, install the **Remote - SSH** extension, then run **Remote-SSH: Connect to Host** with `root@SERVER-IP`. Open a terminal there, and run:

```sh
curl -fsSL https://get.docker.com | sh          # installs Docker
apt-get install -y rsync ufw
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
```

Only ports 22 (SSH), 80 and 443 are open. The database and the portal itself are not reachable from outside.

## 3. Send the files

On **your own computer**, from the repository root:

```sh
prototype/deploy/send.sh root@SERVER-IP
```

It copies the folders the portal needs, and none of your `.env` files, virtual environments or backups. Run it again whenever the rules, model or portal code change.

## 4. Start it

On the **server** (VS Code's server terminal or `ssh root@SERVER-IP`):

```sh
cd ~/portal/prototype/deploy
./setup.sh SERVER-IP        # writes .env with random secrets. Keep that file.
./portal.sh up              # builds and starts everything
./portal.sh status
```

Do not delete `.env` later: the database was set up with its passwords.

## 5. Copy your data across, once

On **your own computer**, with the local portal running:

```sh
prototype/deploy/move-data.sh root@SERVER-IP
```

This **replaces** the server's data with your local portal's. Do it once, before anyone approves anything on the server. Doing it again later would erase what people approved there.

It also locks the made-up users (`steward`, `approver-lending` and the rest) on the server, so they cannot sign in.

## 6. Create the accounts

On the server:

```sh
./portal.sh users add alice steward
./portal.sh users add bob approver "Head of Commercial Lending"
./portal.sh users list
```

It asks for a password (12 characters or more; use a long one, since the internet can reach the sign-in). An approver can approve only items owned by their role. Roles are in [../workflow/manage.py](../workflow/manage.py) (`DEMO_USERS`), and the portal's Review page shows each item's owner.

Create at least one `steward` and one approver for each role whose items you want approved. A person cannot approve what they sent.

## 7. Open it

Go to `https://SERVER-IP`. The browser says the connection is not private, because there is no domain name and so no public authority has vouched for the certificate. The traffic is still encrypted. Choose **Advanced**, then **Continue**. Each person does this once per browser.

To stop the warning, give the server a domain name later. Caddy then gets a real certificate by itself; edit `Caddyfile` to use the name.

## Day to day

| Task | Where | Command |
| --- | --- | --- |
| New rules or code | your computer, then the server | `send.sh root@SERVER-IP`, then `./portal.sh up` |
| Load new or reworded rules as drafts | server | `./portal.sh sync` |
| Look at the logs | server | `./portal.sh logs` (or `logs caddy`) |
| Back up now | server | `./portal.sh backup` |
| Fetch backups to your computer | your computer | `scp -r root@SERVER-IP:portal/prototype/deploy/backups ~/portal-backups` |
| Stop it | server | `./portal.sh stop` |

Do not run `docker compose down -v` on the server: it erases the database, and the approvals with it.

## Keep in mind

- **The server's disk holds the only copy** of the approvals. Fetch the backups now and then. If the provider deletes the server, for example when the bill lapses, the data goes with it.
- There is no limit on sign-in attempts, so use long passwords and give accounts only to people who need them.
- Approvals here are not audit evidence. For real use the portal needs the bank's sign-in and an audit trail, on the bank's own servers.
- Rules and terms come from your documents. Be sure you may share them before inviting anyone outside the bank.
- Apply the server's security updates now and then: `apt-get update && apt-get -y upgrade`.

## Files

| File | Purpose |
| --- | --- |
| `docker-compose.yml` | Caddy (the only open door), the database, the portal, the backups |
| `Caddyfile` | HTTPS for an IP address, with a certificate Caddy makes itself |
| `setup.sh` | Writes `.env` with random secrets, once |
| `portal.sh` | Start, stop, users, backups, restore, sync |
| `send.sh`, `move-data.sh` | Run on your computer: copy the files, copy the data |

Tested on one machine (an HTTPS address, the restore of live data, named sign-in, locked made-up users). Not yet tried on a rented server.
