# Kubernetes Deployment

JobRadar deploys to a k3s cluster on an AWS EC2 instance.

## One-time Setup

### 1. Launch an EC2 instance (AWS Free Tier)

- AMI: Ubuntu 22.04 LTS
- Instance type: `t2.micro` (free tier) or `t3.small` for more headroom
- Open ports: 22 (SSH), 80 (HTTP), 443 (HTTPS), 6443 (kubectl)

### 2. Install k3s

```bash
curl -sfL https://get.k3s.io | sh -
```

k3s includes the NGINX ingress controller and a local storage provisioner out of the box.

### 3. Get your kubeconfig

```bash
sudo cat /etc/rancher/k3s/k3s.yaml
```

Replace `127.0.0.1` with your EC2 public IP. Base64-encode this and store it as
`KUBECONFIG_STAGING` and `KUBECONFIG_PRODUCTION` GitHub Actions secrets.

```bash
cat k3s.yaml | base64
```

### 4. Create namespaces

```bash
kubectl create namespace jobradar-staging
kubectl create namespace jobradar-production
```

### 5. Create secrets

```bash
# Staging
kubectl create secret generic tracker-api-secrets \
  --from-literal=DATABASE_URL='your-neon-db-url' \
  --from-literal=SECRET_KEY='$(python3 -c "import secrets; print(secrets.token_hex(32))")' \
  -n jobradar-staging

# Production (same command, different namespace)
kubectl create secret generic tracker-api-secrets \
  --from-literal=DATABASE_URL='your-neon-db-url' \
  --from-literal=SECRET_KEY='$(python3 -c "import secrets; print(secrets.token_hex(32))")' \
  -n jobradar-production
```

## Deploying

GitHub Actions deploys staging on every push to `main` and production on a `vX.Y.Z` tag.
Both run `scripts/deploy.py`, which you can also run yourself:

```bash
scripts/deploy.py staging <commit-sha>
scripts/deploy.py production vX.Y.Z
scripts/deploy.py staging <commit-sha> --dry-run   # checks against the cluster, changes nothing
```

It sets the image tag before applying, then rolls out one service at a time. Staging and
production share one node, and restarting everything at once has taken production down.

**Image tags.** The manifests in `base/` say `:staging`, the tag CI moves to the newest build
of `main`. `kubectl apply -k k8s/overlays/<env>` still works (on a new cluster, for example),
but it puts all six services on `:staging` at once, **in production too**. On a running cluster
use the script with the tag you want.

**Disk:** the node's root disk was 82% full on 2026-12-16; at 85% the kubelet starts deleting unused images.

## Useful Commands

```bash
# Check running pods
kubectl get pods -n jobradar-staging

# View tracker-api logs
kubectl logs -l app=tracker-api -n jobradar-staging --follow

# Check ingress
kubectl get ingress -n jobradar-staging

# Restart a deployment
kubectl rollout restart deployment/jobradar-tracker-api -n jobradar-staging
```
