"""Conservative robots.txt interpretation for selected crawler tokens."""
import re
from urllib.parse import urlsplit, unquote_to_bytes

AI_AGENTS = ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User", "Google-Extended", "CCBot")

def normalize(value):
    # Decode only percent-encoded unreserved ASCII; preserve encoded delimiters.
    value = re.sub(r"%([0-9a-fA-F]{2})", lambda m: chr(int(m[1], 16)) if chr(int(m[1], 16)) in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~" else m[0].upper(), value)
    return "".join(c if ord(c) < 128 else "".join("%%%02X" % b for b in c.encode("utf-8")) for c in value)

def parse_robots(text):
    groups, agents, rules, sitemaps = [], [], [], []
    seen_rule = False
    for line in text.lstrip("\ufeff").splitlines():
        key, sep, value = line.split("#", 1)[0].partition(":")
        if not sep:
            continue
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent" and value:
            if seen_rule:
                groups.append((agents, rules))
                agents, rules, seen_rule = [], [], False
            agents.append(value.lower())
        elif key in ("allow", "disallow") and agents:
            seen_rule = True
            if value.startswith("/"):
                rules.append((key, normalize(value)))
        elif key == "sitemap" and value:
            sitemaps.append(value)
    if agents:
        groups.append((agents, rules))
    return groups, sitemaps

def evaluate(groups, agent, path):
    token = agent.lower()
    selected = [rules for agents, rules in groups if token in agents]
    if not selected:
        selected = [rules for agents, rules in groups if "*" in agents]
    path = normalize(path)
    matches = []
    for rules in selected:
        for directive, pattern in rules:
            anchored = pattern.endswith("$")
            raw = pattern[:-1] if anchored else pattern
            # Linear wildcard matching: avoid regex backtracking on hostile input.
            pieces = raw.split("*")
            if not path.startswith(pieces[0]):
                continue
            pos = len(pieces[0])
            ok = True
            for i, piece in enumerate(pieces[1:], 1):
                if anchored and i == len(pieces) - 1:
                    at = len(path) - len(piece)
                    if at < pos or not path.endswith(piece):
                        ok = False
                        break
                else:
                    at = path.find(piece, pos)
                    if at < 0:
                        ok = False
                        break
                pos = at + len(piece)
            if ok and (not anchored or pos == len(path)):
                specificity = len(unquote_to_bytes(raw.replace("*", "")))
                matches.append((specificity, directive == "allow", pattern))
    if not matches:
        return {"decision": "allowed", "matched_rule": None}
    _, allowed, pattern = max(matches)
    return {"decision": "allowed" if allowed else "disallowed", "matched_rule": {"directive": "allow" if allowed else "disallow", "pattern": pattern}}

def robots_report(text, path, agents):
    groups, sitemaps = parse_robots(text)
    return {"status": "evaluated", "path": path, "agents": {agent: evaluate(groups, agent, path) for agent in agents}, "sitemaps": sitemaps[:100], "scope": "robots.txt policy for supplied crawler tokens only; not proof of actual access, indexing or AI citation"}
