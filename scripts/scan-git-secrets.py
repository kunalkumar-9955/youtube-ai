"""
TubePilot AI - Git Secrets & Credential Exposure Scanner
Scans tracked repository files and git log history for exposed API keys, private keys, and passwords.
Never prints discovered secret values.
"""
import os
import re
import subprocess
import sys

SECRET_PATTERNS = [
    (r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----", "Private Cryptographic Key"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS Access Key"),
    (r"\bsk-[A-Za-z0-9]{20,}\b", "OpenAI / Cloud LLM Secret Key"),
    (r"\bsk-ant-[A-Za-z0-9]{20,}\b", "Anthropic Secret Key"),
    (r"\bAIza[0-9A-Za-z\-_]{35}\b", "Google API Key"),
    (r"\bghp_[0-9a-zA-Z]{36}\b", "GitHub Personal Access Token"),
    (r"(?:password|passwd|secret)\s*[:=]\s*['\"][^'\"]{8,}['\"]", "Hardcoded Password / Secret Assignment"),
]

# Patterns or files allowed (like dummy test strings or env templates)
ALLOWLIST_FILES = {
    ".env.example",
    "scripts/test-all.ps1",
    "scripts/scan-git-secrets.py",
}

ALLOWLIST_SUBSTRINGS = [
    "django-insecure-tubepilot",
    "AIzaSyFakeKeyInvalidTesting123",
]

def scan_text(text: str, source_label: str):
    findings = []
    is_test_file = "/tests/" in source_label.replace("\\", "/") or "test_" in source_label
    for line_no, line in enumerate(text.splitlines(), start=1):
        if any(allowed in line for allowed in ALLOWLIST_SUBSTRINGS):
            continue
        for pattern, label in SECRET_PATTERNS:
            # Skip generic test dummy password matches inside test files
            if is_test_file and "Password / Secret Assignment" in label:
                continue
            if re.search(pattern, line, re.IGNORECASE):
                findings.append((source_label, line_no, label))
    return findings

def scan_tracked_files():
    print("=== Scanning All Git Tracked Files ===")
    res = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True)
    files = res.stdout.splitlines()
    total_findings = []
    
    for rel_path in files:
        if rel_path in ALLOWLIST_FILES:
            continue
        if not os.path.exists(rel_path):
            continue
        try:
            with open(rel_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            findings = scan_text(content, rel_path)
            total_findings.extend(findings)
        except Exception:
            pass
            
    print(f"Scanned {len(files)} tracked files. Potential secret exposures: {len(total_findings)}")
    return total_findings

def scan_git_history(max_commits=20):
    print(f"\n=== Scanning Last {max_commits} Git Commits & Diffs ===")
    res = subprocess.run(["git", "log", f"-n{max_commits}", "-p"], capture_output=True, text=True, check=True)
    lines = res.stdout.splitlines()
    findings = []
    current_file = "commit_metadata"
    
    for line_no, line in enumerate(lines, start=1):
        if line.startswith("diff --git"):
            parts = line.split()
            if len(parts) >= 4:
                current_file = parts[3].lstrip("b/")
        if any(allowed in line for allowed in ALLOWLIST_SUBSTRINGS):
            continue
        is_test = "/tests/" in current_file or "test_" in current_file
        for pattern, label in SECRET_PATTERNS:
            if is_test and "Password / Secret Assignment" in label:
                continue
            if re.search(pattern, line, re.IGNORECASE):
                findings.append((f"git-history:{current_file}", line_no, label))
                
    print(f"Scanned {max_commits} commits in history. Potential secret exposures: {len(findings)}")
    return findings

def main():
    tracked_findings = scan_tracked_files()
    history_findings = scan_git_history()
    
    all_findings = tracked_findings + history_findings
    if all_findings:
        print("\n[SECURITY ALERT] Secrets detected! (Sanitized report):", file=sys.stderr)
        for src, line, label in all_findings:
            print(f"  - [{label}] at {src}:{line}", file=sys.stderr)
        sys.exit(1)
    else:
        print("\n[SECURITY VERIFIED] Zero credentials, API keys, or private keys found in repo or history.")
        sys.exit(0)

if __name__ == '__main__':
    main()
