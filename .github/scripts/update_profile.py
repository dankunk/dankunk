#!/usr/bin/env python3
"""Regenerate Black Moss / Washi Moss 2x2 Lego contribution SVGs and recent PR table.

Uses Python standard library only (no third-party dependencies).
Reads GH_TOKEN (or GITHUB_TOKEN) and GITHUB_REPOSITORY_OWNER (default: dankunk).
"""

import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS_DIR = os.path.join(REPO_ROOT, "assets")
README_PATH = os.path.join(REPO_ROOT, "README.md")

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "dankunk")
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""

THEMES = {
    "dark": {
        "bg0": "#060807",
        "bg1": "#0a0e0b",
        "bg2": "#0d110e",
        "surface": "#131d16",
        "border": "#2b4031",
        "fg": "#a8bc9e",
        "fg_bright": "#b8caa8",
        "fg_dim": "#6e876c",
        "muted": "#435c46",
        "green": "#8fb874",
        "yellow": "#b58e4c",
        "orange": "#c46a3a",
        "red": "#a83e36",
        "cyan": "#6e9e68",
        "web_line": "#2b4031",
        "web_outer": "#435c46",
        "radar_fill": "#8fb874",
        "radar_stroke": "#a4cc88",
        "pie_stroke": "#0d110e",
        "pie_colors": ["#8fb874", "#b58e4c", "#c46a3a", "#6e9e68", "#a83e36", "#6e876c"],
        "bricks": [
            ("#151f18", "#0b110d", "#101812", "#26382b"),
            ("#2f4c35", "#1b2e20", "#243b29", "#46694e"),
            ("#5c8553", "#365231", "#486b41", "#7ea875"),
            ("#8fb874", "#5c7d48", "#749a5c", "#aed296"),
            ("#b58e4c", "#7c5f2d", "#9a773c", "#d0aa6a"),
            ("#c46a3a", "#85421f", "#a6552c", "#de8a5c"),
        ],
        "plate_base": "#0b100c",
        "plate_edge_l": "#060907",
        "plate_edge_r": "#101812",
        "brick_seam": "#060807",
    },
    "light": {
        "bg0": "#f3f1e7",
        "bg1": "#ece9dc",
        "bg2": "#e9e5d7",
        "surface": "#e3dfd0",
        "border": "#b8c2ac",
        "fg": "#243328",
        "fg_bright": "#141f17",
        "fg_dim": "#4d6350",
        "muted": "#6c7f6d",
        "green": "#3f6e33",
        "yellow": "#8a6620",
        "orange": "#a24c20",
        "red": "#8f2f28",
        "cyan": "#3f6d4c",
        "web_line": "#c2ccb6",
        "web_outer": "#8e9f86",
        "radar_fill": "#3f6e33",
        "radar_stroke": "#2f5825",
        "pie_stroke": "#f3f1e7",
        "pie_colors": ["#3f6e33", "#8a6620", "#a24c20", "#4b7a57", "#8f2f28", "#6c7f6d"],
        "bricks": [
            ("#e4e0d2", "#c4bfb0", "#d4d0c2", "#f0ece0"),
            ("#a9be9c", "#7b916e", "#91a884", "#c2d6b5"),
            ("#6b925d", "#47683c", "#587c4b", "#89b07b"),
            ("#3f6e33", "#26471e", "#325a28", "#598c4a"),
            ("#9c752c", "#6c4f19", "#846222", "#ba944b"),
            ("#b05427", "#7c3413", "#96431c", "#cf7345"),
        ],
        "plate_base": "#dcd8ca",
        "plate_edge_l": "#bab5a6",
        "plate_edge_r": "#cac6b8",
        "brick_seam": "#f3f1e7",
    },
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalIssueContributions
      totalPullRequestContributions
      totalPullRequestReviewContributions
      totalRepositoryContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            weekday
          }
        }
      }
      commitContributionsByRepository(maxRepositories: 100) {
        contributions { totalCount }
        repository {
          nameWithOwner
          primaryLanguage { name }
        }
      }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes {
        stargazerCount
        forkCount
      }
    }
  }
}
"""


def api_request(url, data=None):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "dankunk-profile-updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    body = json.dumps(data).encode("utf-8") if data is not None else None
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_profile_data():
    if not TOKEN:
        raise RuntimeError("GH_TOKEN or GITHUB_TOKEN must be set to query GitHub GraphQL API.")
    gql = api_request(
        "https://api.github.com/graphql",
        {"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}},
    )
    if "errors" in gql:
        raise RuntimeError(f"GraphQL errors: {gql['errors']}")

    user = gql["data"]["user"]
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    stars = sum(r["stargazerCount"] for r in user["repositories"]["nodes"])
    forks = sum(r["forkCount"] for r in user["repositories"]["nodes"])

    lang_counts = Counter()
    for item in cc["commitContributionsByRepository"]:
        cnt = item["contributions"]["totalCount"]
        lang = (item["repository"]["primaryLanguage"] or {}).get("name") or "Other"
        lang_counts[lang] += cnt

    other_total = lang_counts.pop("Other", 0)
    top = lang_counts.most_common(5)
    top_names = {k for k, _ in top}
    for k, v in lang_counts.items():
        if k not in top_names:
            other_total += v
    if other_total > 0:
        top.append(("Other", other_total))

    return {
        "weeks": weeks,
        "days": days,
        "total": cal["totalContributions"],
        "start": days[0]["date"],
        "end": days[-1]["date"],
        "stars": stars,
        "forks": forks,
        "radar": [
            ("Commit", cc["totalCommitContributions"]),
            ("Issue", cc["totalIssueContributions"]),
            ("PullReq", cc["totalPullRequestContributions"]),
            ("Review", cc["totalPullRequestReviewContributions"]),
            ("Repo", cc["totalRepositoryContributions"]),
        ],
        "langs": top,
    }


def fetch_recent_prs(limit=25):
    q = urllib.parse.quote(f"is:pr author:{USERNAME} is:public")
    url = f"https://api.github.com/search/issues?q={q}&sort=updated&order=desc&per_page={limit}"
    res = api_request(url)
    items = res.get("items", [])

    # Keep only merged or open PRs (skip closed-unmerged PRs)
    rows = []
    for item in items:
        state = item.get("state", "")
        pr_info = item.get("pull_request") or {}
        merged = bool(pr_info.get("merged_at"))
        if state == "closed" and not merged:
            continue
        status = "merged" if merged else "open"
        repo_url = item.get("repository_url", "")
        repo = "/".join(repo_url.split("/")[-2:])
        if repo.lower() == f"{USERNAME}/{USERNAME}".lower():
            continue
        rows.append(
            {
                "repo": repo,
                "number": item["number"],
                "title": item["title"].strip(),
                "url": item["html_url"],
                "status": status,
                "updated_at": item.get("updated_at", ""),
            }
        )
    return rows


def xml_esc(s):
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def brick_level(cnt):
    if cnt <= 0:
        return 0
    if cnt <= 2:
        return 1
    if cnt <= 5:
        return 2
    if cnt <= 10:
        return 3
    if cnt <= 18:
        return 4
    return 5


def brick_courses(cnt):
    if cnt <= 0:
        return 0
    if cnt == 1:
        return 1
    if cnt == 2:
        return 2
    if cnt <= 4:
        return 3
    if cnt <= 6:
        return 4
    if cnt <= 10:
        return 5
    if cnt <= 15:
        return 6
    if cnt <= 20:
        return 7
    return 8


def render_radar(t, radar_vals, cx=1025, cy=218, radius=132):
    n = 5
    ring_labels = ["1", "10", "100", "1K"]
    max_exp = 3.0

    def pt(i, frac):
        ang = -math.pi / 2 + 2 * math.pi * i / n
        return (cx + radius * frac * math.cos(ang), cy + radius * frac * math.sin(ang))

    elems = []
    for ri in range(1, 4):
        frac = ri / max_exp
        pts = " ".join(f"{pt(i, frac)[0]:.1f},{pt(i, frac)[1]:.1f}" for i in range(n))
        sw = "1.2" if ri == 3 else "0.9"
        col = t["web_outer"] if ri == 3 else t["web_line"]
        dash = "" if ri == 3 else ' stroke-dasharray="4,4"'
        elems.append(f'      <polygon points="{pts}" fill="none" stroke="{col}" stroke-width="{sw}"{dash}/>')

    elems.append(f'      <circle cx="{cx}" cy="{cy}" r="2.2" fill="{t["muted"]}"/>')

    for i in range(n):
        x2, y2 = pt(i, 1.0)
        elems.append(
            f'      <line x1="{cx}" y1="{cy}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{t["web_line"]}" stroke-width="0.9" stroke-dasharray="4,4"/>'
        )

    for ri, lbl in enumerate(ring_labels):
        y = cy - radius * (ri / max_exp)
        elems.append(
            f'      <text x="{cx + 6}" y="{y + 3:.1f}" class="mono" font-size="11" fill="{t["muted"]}">{lbl}</text>'
        )

    data_pts = []
    dots = []
    for i, (label, val) in enumerate(radar_vals):
        frac = 0.05 if val <= 0 else min(1.0, max(0.08, math.log10(val) / max_exp))
        px, py = pt(i, frac)
        data_pts.append(f"{px:.1f},{py:.1f}")
        dots.append(
            f'      <circle cx="{px:.1f}" cy="{py:.1f}" r="4.2" fill="{t["radar_stroke"]}" stroke="{t["bg2"]}" stroke-width="1.5"><title>{xml_esc(label)}: {val}</title></circle>'
        )

    elems.append(
        f'      <polygon points="{" ".join(data_pts)}" fill="{t["radar_fill"]}" fill-opacity="0.30" stroke="{t["radar_stroke"]}" stroke-width="2.6" stroke-linejoin="round" class="radarPulse"/>'
    )
    elems.extend(dots)

    label_offsets = [
        (0, -28, "middle"),
        (16, -2, "start"),
        (12, 18, "start"),
        (-12, 18, "end"),
        (-16, -2, "end"),
    ]
    for i, ((lbl, val), (dx, dy, anchor)) in enumerate(zip(radar_vals, label_offsets)):
        lx, ly = pt(i, 1.0)
        elems.append(
            f'      <text x="{lx + dx:.1f}" y="{ly + dy:.1f}" text-anchor="{anchor}" class="sans" font-size="20" font-weight="600" fill="{t["fg_bright"]}">{xml_esc(lbl)}</text>'
        )
        elems.append(
            f'      <text x="{lx + dx:.1f}" y="{ly + dy + 17:.1f}" text-anchor="{anchor}" class="mono" font-size="12" fill="{t["fg_dim"]}">{val}</text>'
        )

    elems.append(
        f'      <text x="{cx}" y="{cy + radius + 54:.1f}" text-anchor="middle" class="mono" font-size="11.5" fill="{t["muted"]}">past year · PRs = opened (all states)</text>'
    )

    return "\n".join(elems)


def render_donut(t, langs, cx=168, cy=650, r_out=112, r_in=62):
    total = sum(v for _, v in langs) or 1
    elems = []
    angle = -math.pi / 2

    for idx, (name, val) in enumerate(langs):
        col = t["pie_colors"][idx % len(t["pie_colors"])]
        frac = val / total
        sweep = frac * 2 * math.pi
        end = angle + sweep
        large = 1 if sweep > math.pi else 0

        x0, y0 = cx + r_out * math.cos(angle), cy + r_out * math.sin(angle)
        x1, y1 = cx + r_out * math.cos(end), cy + r_out * math.sin(end)
        xi1, yi1 = cx + r_in * math.cos(end), cy + r_in * math.sin(end)
        xi0, yi0 = cx + r_in * math.cos(angle), cy + r_in * math.sin(angle)

        if frac >= 0.999:
            d = (
                f"M{cx},{cy - r_out} A{r_out},{r_out} 0 1 1 {cx},{cy + r_out} A{r_out},{r_out} 0 1 1 {cx},{cy - r_out} "
                f"M{cx},{cy - r_in} A{r_in},{r_in} 0 1 0 {cx},{cy + r_in} A{r_in},{r_in} 0 1 0 {cx},{cy - r_in} Z"
            )
        else:
            d = (
                f"M{x0:.2f},{y0:.2f} A{r_out},{r_out} 0 {large} 1 {x1:.2f},{y1:.2f} "
                f"L{xi1:.2f},{yi1:.2f} A{r_in},{r_in} 0 {large} 0 {xi0:.2f},{yi0:.2f} Z"
            )
        elems.append(
            f'      <path d="{d}" fill="{col}" stroke="{t["pie_stroke"]}" stroke-width="2.5"><title>{xml_esc(name)}: {val} commits ({100*frac:.1f}%)</title></path>'
        )
        angle = end

    elems.append(
        f'      <text x="{cx}" y="{cy - 10}" text-anchor="middle" class="mono" font-size="12.5" fill="{t["fg_dim"]}">commits</text>'
    )
    elems.append(
        f'      <text x="{cx}" y="{cy + 12}" text-anchor="middle" class="mono" font-size="21" font-weight="700" fill="{t["fg_bright"]}">{total}</text>'
    )
    elems.append(
        f'      <text x="{cx}" y="{cy + 28}" text-anchor="middle" class="mono" font-size="10.5" fill="{t["muted"]}">past year</text>'
    )

    lx = 314
    ly_start = 562
    row_h = 33
    for idx, (name, val) in enumerate(langs):
        col = t["pie_colors"][idx % len(t["pie_colors"])]
        pct = 100.0 * val / total
        ry = ly_start + idx * row_h
        elems.append(f'      <rect x="{lx}" y="{ry}" width="18" height="18" rx="3.5" fill="{col}"/>')
        elems.append(
            f'      <text x="{lx + 28}" y="{ry + 14.5}" class="sans" font-size="18.5" font-weight="500" fill="{t["fg_bright"]}">{xml_esc(name)}</text>'
        )
        elems.append(
            f'      <text x="{lx + 225}" y="{ry + 14}" text-anchor="end" class="mono" font-size="13" fill="{t["fg_dim"]}">{pct:.1f}%</text>'
        )

    return "\n".join(elems)


def render_2x2_lego_grid(t, weeks):
    n_weeks = len(weeks)
    ux, uy = 18.6, 10.75
    vx, vy = -21.0, 12.15
    brick_h = 12.6
    origin_x = 178.0
    origin_y = 148.0

    def iso(col, row, z=0.0):
        return (origin_x + col * ux + row * vx, origin_y + col * uy + row * vy - z)

    def poly(pts):
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    elems = []
    bp_t = 12.0
    p_top = iso(-0.52, -0.52, 0)
    p_rgt = iso(n_weeks - 0.48, -0.52, 0)
    p_bot = iso(n_weeks - 0.48, 6.52, 0)
    p_lft = iso(-0.52, 6.52, 0)
    elems.append(
        f'      <polygon points="{poly([p_lft, p_bot, (p_bot[0], p_bot[1]+bp_t), (p_lft[0], p_lft[1]+bp_t)])}" fill="{t["plate_edge_l"]}" stroke="{t["border"]}" stroke-width="0.9"/>'
    )
    elems.append(
        f'      <polygon points="{poly([p_bot, p_rgt, (p_rgt[0], p_rgt[1]+bp_t), (p_bot[0], p_bot[1]+bp_t)])}" fill="{t["plate_edge_r"]}" stroke="{t["border"]}" stroke-width="0.9"/>'
    )
    elems.append(
        f'      <polygon points="{poly([p_top, p_rgt, p_bot, p_lft])}" fill="{t["plate_base"]}" stroke="{t["border"]}" stroke-width="1.2"/>'
    )

    stud_offsets = [(-0.225, -0.225), (-0.225, 0.225), (0.225, -0.225), (0.225, 0.225)]
    stud_offsets.sort(key=lambda s: (s[0] * uy + s[1] * vy, s[0] * ux + s[1] * vx))

    def draw_stud(sx, sy, z, top_c, left_c, right_c, rim_c, scale=1.0, cls=""):
        rx = 3.55 * scale
        ry = 2.02 * scale
        sh = 2.9 * scale
        body = (
            f"M{sx - rx:.1f},{sy - z:.1f} "
            f"L{sx - rx:.1f},{sy - z - sh:.1f} "
            f"A{rx:.2f},{ry:.2f} 0 0 0 {sx + rx:.1f},{sy - z - sh:.1f} "
            f"L{sx + rx:.1f},{sy - z:.1f} "
            f"A{rx:.2f},{ry:.2f} 0 0 1 {sx - rx:.1f},{sy - z:.1f} Z"
        )
        return [
            f'      <path d="{body}" fill="{right_c}" stroke="{left_c}" stroke-width="0.45"{cls}/>',
            f'      <ellipse cx="{sx:.1f}" cy="{sy - z - sh:.1f}" rx="{rx:.2f}" ry="{ry:.2f}" fill="{top_c}" stroke="{rim_c}" stroke-width="0.6"{cls}/>',
        ]

    cells = []
    for wi, w in enumerate(weeks):
        for d in w["contributionDays"]:
            sx, sy = iso(wi, d["weekday"], 0)
            cells.append((sy, sx, wi, d["weekday"], d))
    cells.sort(key=lambda item: (item[0], item[1]))

    inset = 0.455
    for _, _, col, row, d in cells:
        cnt = d["contributionCount"]
        lv = brick_level(cnt)
        courses = brick_courses(cnt)
        top_c, left_c, right_c, rim_c = t["bricks"][lv]

        v_top = iso(col - inset, row - inset, 0)
        v_rgt = iso(col + inset, row - inset, 0)
        v_bot = iso(col + inset, row + inset, 0)
        v_lft = iso(col - inset, row + inset, 0)

        if courses == 0:
            elems.append(
                f'      <polygon points="{poly([v_top, v_rgt, v_bot, v_lft])}" fill="{top_c}" stroke="{t["plate_edge_l"]}" stroke-width="0.65"/>'
            )
            for dc, dr in stud_offsets:
                sx, sy = iso(col + dc, row + dr, 0)
                elems.extend(draw_stud(sx, sy, 0.0, top_c, left_c, right_c, rim_c, scale=0.86))
            continue

        total_h = courses * brick_h
        vt_top = (v_top[0], v_top[1] - total_h)
        vt_rgt = (v_rgt[0], v_rgt[1] - total_h)
        vt_bot = (v_bot[0], v_bot[1] - total_h)
        vt_lft = (v_lft[0], v_lft[1] - total_h)
        cls = ' class="emberBrick"' if lv == 5 else ""

        elems.append(
            f'      <polygon points="{poly([vt_lft, vt_bot, v_bot, v_lft])}" fill="{left_c}" stroke="{t["brick_seam"]}" stroke-opacity="0.45" stroke-width="0.5"{cls}/>'
        )
        elems.append(
            f'      <polygon points="{poly([vt_bot, vt_rgt, v_rgt, v_bot])}" fill="{right_c}" stroke="{t["brick_seam"]}" stroke-opacity="0.45" stroke-width="0.5"{cls}/>'
        )
        for c_i in range(1, courses):
            sz = c_i * brick_h
            elems.append(
                f'      <path d="M{v_lft[0]:.1f},{v_lft[1]-sz:.1f} L{v_bot[0]:.1f},{v_bot[1]-sz:.1f} L{v_rgt[0]:.1f},{v_rgt[1]-sz:.1f}" stroke="{t["brick_seam"]}" stroke-opacity="0.52" stroke-width="0.7" fill="none"/>'
            )
        elems.append(
            f'      <polygon points="{poly([vt_top, vt_rgt, vt_bot, vt_lft])}" fill="{top_c}" stroke="{rim_c}" stroke-width="0.65"{cls}/>'
        )
        for dc, dr in stud_offsets:
            sx, sy = iso(col + dc, row + dr, total_h)
            elems.extend(draw_stud(sx, sy, 0.0, top_c, left_c, right_c, rim_c, scale=0.94, cls=cls))

    return "\n".join(elems)


def render_gitblock(mode, data):
    t = THEMES[mode]
    W, H = 1280, 850
    radar_svg = render_radar(t, data["radar"])
    donut_svg = render_donut(t, data["langs"])
    lego_svg = render_2x2_lego_grid(t, data["weeks"])
    date_str = f"past year · {data['start']} / {data['end']}"
    star_lbl = "star" if data["stars"] == 1 else "stars"
    fork_lbl = "fork" if data["forks"] == 1 else "forks"

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" fill="none" role="img" aria-label="GitHub 3D 2x2 Lego contribution graph with language donut chart and activity radar chart: {data['total']} contributions">
  <defs>
    <linearGradient id="gbBg-{mode}" x1="0" y1="0" x2="{W}" y2="{H}" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{t['bg0']}"/>
      <stop offset="55%" stop-color="{t['bg2']}"/>
      <stop offset="100%" stop-color="{t['surface']}"/>
    </linearGradient>
    <radialGradient id="gbGlow-{mode}" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(640 430) rotate(28) scale(520 220)">
      <stop offset="0%" stop-color="{t['green']}" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="{t['green']}" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="gbClip-{mode}">
      <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12"/>
    </clipPath>
    <style>
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', 'Liberation Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
      .sans {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Liberation Sans', Helvetica, Arial, sans-serif; }}
      @keyframes emberBreath {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.82; }}
      }}
      @keyframes radarBreath {{
        0%, 100% {{ fill-opacity: 0.32; }}
        50% {{ fill-opacity: 0.18; }}
      }}
      .emberBrick {{ animation: emberBreath 3.6s ease-in-out infinite; }}
      .radarPulse {{ animation: radarBreath 5.2s ease-in-out infinite; }}
    </style>
  </defs>

  <g clip-path="url(#gbClip-{mode})">
    <rect width="{W}" height="{H}" fill="url(#gbBg-{mode})"/>
    <rect width="{W}" height="{H}" fill="url(#gbGlow-{mode})"/>

    <rect x="28" y="24" width="10" height="10" rx="2" fill="{t['green']}"/>
    <text x="46" y="34" class="mono" font-size="14" fill="{t['fg_dim']}">contributions.svg</text>
    <text x="1250" y="34" text-anchor="end" class="mono" font-size="16" fill="{t['fg_dim']}">{date_str}</text>

    <g id="lego-grid">
{lego_svg}
    </g>

    <g id="radar-chart">
{radar_svg}
    </g>

    <g id="language-donut">
{donut_svg}
    </g>

    <g id="summary-row">
      <text x="415" y="808" text-anchor="end" class="sans" font-size="31" font-weight="800" fill="{t['fg_bright']}">{data['total']}</text>
      <text x="425" y="807" text-anchor="start" class="sans" font-size="21" fill="{t['fg_dim']}">contributions</text>
      <text x="462" y="827" text-anchor="middle" class="mono" font-size="11.5" fill="{t['muted']}">past year</text>

      <line x1="576" y1="782" x2="576" y2="824" stroke="{t['border']}" stroke-width="1.2"/>

      <g transform="translate(600, 783) scale(1.65)">
        <path fill-rule="evenodd" d="M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25zm0 2.445L6.615 5.5a.75.75 0 01-.564.41l-3.097.45 2.24 2.184a.75.75 0 01.216.664l-.528 3.084 2.769-1.456a.75.75 0 01.698 0l2.77 1.456-.53-3.084a.75.75 0 01.216-.664l2.24-2.183-3.096-.45a.75.75 0 01-.564-.41L8 2.694v.001z" fill="{t['yellow']}"/>
      </g>
      <text x="633" y="808" text-anchor="start" class="sans" font-size="30" font-weight="700" fill="{t['fg_bright']}">{data['stars']}</text>
      <text x="660" y="807" text-anchor="start" class="sans" font-size="20" fill="{t['fg_dim']}">{star_lbl}</text>

      <g transform="translate(730, 783) scale(1.65)">
        <path fill-rule="evenodd" d="M5 3.25a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm0 2.122a2.25 2.25 0 10-1.5 0v.878A2.25 2.25 0 005.75 8.5h1.5v2.128a2.251 2.251 0 101.5 0V8.5h1.5a2.25 2.25 0 002.25-2.25v-.878a2.25 2.25 0 10-1.5 0v.878a.75.75 0 01-.75.75h-4.5A.75.75 0 015 6.25v-.878zm3.75 7.378a.75.75 0 11-1.5 0 .75.75 0 011.5 0zm3-8.75a.75.75 0 100-1.5.75.75 0 000 1.5z" fill="{t['green']}"/>
      </g>
      <text x="762" y="808" text-anchor="start" class="sans" font-size="30" font-weight="700" fill="{t['fg_bright']}">{data['forks']}</text>
      <text x="789" y="807" text-anchor="start" class="sans" font-size="20" fill="{t['fg_dim']}">{fork_lbl}</text>
      <text x="717" y="827" text-anchor="middle" class="mono" font-size="11.5" fill="{t['muted']}">all-time · public non-fork repos</text>
    </g>
  </g>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" stroke="{t['border']}" stroke-width="1.5"/>
</svg>
'''


def build_pr_table_md(prs, max_rows=6):
    if not prs:
        return ""
    # Group by (repo, status) ordered by most recent activity so one busy repo
    # doesn't push other projects off the table.
    groups = {}
    order = []
    for pr in prs:
        key = (pr["repo"], pr["status"])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(pr)

    lines = [
        "| Project | Contribution | Status |",
        "| :--- | :--- | :---: |",
    ]
    for repo, status in order[:max_rows]:
        items = groups[(repo, status)]
        lead = items[0]
        if len(items) == 1:
            desc = f"{lead['title'].replace('|', '\\|').replace('&', '&amp;')} (`#{lead['number']}`)"
            word = "PR"
        else:
            parts = [
                f"{p['title'].replace('|', '\\|').replace('&', '&amp;')} (`#{p['number']}`)"
                for p in items[:4]
            ]
            if len(items) > 4:
                parts.append(f"+{len(items) - 4} more")
            desc = ", ".join(parts)
            word = "PRs"
        if status == "merged":
            badge = f"![Merged](https://img.shields.io/badge/{word}-merged-8fb874?style=flat-square&labelColor=0d110e)"
        else:
            badge = f"![Open](https://img.shields.io/badge/{word}-open-b58e4c?style=flat-square&labelColor=0d110e)"
        lines.append(f"| [`{repo}`]({lead['url']}) | {desc} | {badge} |")
    return "\n".join(lines)


def update_readme_pr_table(table_md):
    if not table_md:
        return
    start_marker = "<!-- PR_TABLE:START -->"
    end_marker = "<!-- PR_TABLE:END -->"
    txt = open(README_PATH, "r", encoding="utf-8").read()
    pattern = re.compile(rf"{re.escape(start_marker)}.*?{re.escape(end_marker)}", re.S)
    if not pattern.search(txt):
        print("PR_TABLE markers not found in README.md; skipping table update.")
        return
    replacement = f"{start_marker}\n{table_md}\n{end_marker}"
    new_txt = pattern.sub(replacement, txt, count=1)
    if new_txt != txt:
        open(README_PATH, "w", encoding="utf-8").write(new_txt)
        print("Updated PR table in README.md")
    else:
        print("PR table unchanged")


def main():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    data = fetch_profile_data()
    for mode in ("dark", "light"):
        svg = render_gitblock(mode, data)
        out = os.path.join(ASSETS_DIR, f"contributions-{mode}.svg")
        open(out, "w", encoding="utf-8").write(svg)
        print(f"Wrote {out} ({len(svg):,} bytes)")

    try:
        prs = fetch_recent_prs()
        table_md = build_pr_table_md(prs, max_rows=6)
        update_readme_pr_table(table_md)
    except urllib.error.HTTPError as e:
        print(f"Warning: failed to fetch recent PRs ({e}); keeping existing PR table.", file=sys.stderr)


if __name__ == "__main__":
    main()
