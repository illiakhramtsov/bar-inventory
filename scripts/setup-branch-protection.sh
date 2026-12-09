#!/usr/bin/env bash
# Вмикає Branch Protection Rules для основної гілки через GitHub REST API (gh CLI):
#   - заборона прямого push: зміни потрапляють у гілку лише через Pull Request;
#   - усі перевірки CI-пайплайну — обов'язкові (required status checks), гілка PR має бути актуальною;
#   - правила діють і для адміністраторів; force-push і видалення гілки заборонені.
#
# Використання:  ./scripts/setup-branch-protection.sh [owner/repo] [branch]
# Потрібно: gh CLI, авторизований користувач з правами admin на репозиторій (gh auth login).
# ВАЖЛИВО: запускати після того, як пайплайн хоча б раз виконався, — тоді GitHub знає назви перевірок.
set -euo pipefail

REPO="${1:-$(gh repo view --json nameWithOwner --jq .nameWithOwner)}"
BRANCH="${2:-main}"

# Назви перевірок = значення `name:` jobs у .github/workflows/ci.yml (для matrix — з підставленим значенням)
REQUIRED_CHECKS=(
  "Python · inventory-service"
  "Python · analytics-service"
  "Frontend"
  "Image · inventory-service"
  "Image · analytics-service"
  "Image · frontend"
  "CI passed"
)

checks_json="$(printf '%s\n' "${REQUIRED_CHECKS[@]}" | python3 -c 'import json,sys; print(json.dumps([{"context": l.strip()} for l in sys.stdin if l.strip()]))')"

echo "Репозиторій: ${REPO}, гілка: ${BRANCH}"
echo "Обов'язкові перевірки:"
printf '  - %s\n' "${REQUIRED_CHECKS[@]}"

gh api --method PUT "repos/${REPO}/branches/${BRANCH}/protection" \
  -H "Accept: application/vnd.github+json" \
  --input - <<EOF
{
  "required_status_checks": {
    "strict": true,
    "checks": ${checks_json}
  },
  "enforce_admins": true,
  "required_pull_request_reviews": {
    "dismiss_stale_reviews": true,
    "required_approving_review_count": 0
  },
  "restrictions": null,
  "required_linear_history": false,
  "allow_force_pushes": false,
  "allow_deletions": false,
  "required_conversation_resolution": true
}
EOF

echo
echo "Поточні правила захисту:"
gh api "repos/${REPO}/branches/${BRANCH}/protection" \
  --jq '{strict: .required_status_checks.strict, checks: [.required_status_checks.checks[].context], enforce_admins: .enforce_admins.enabled, pr_required: (.required_pull_request_reviews != null), force_push: .allow_force_pushes.enabled}'
