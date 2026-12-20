"""Save a local view of public GitHub Actions jobs without uploading the presenter's name."""

import argparse
from datetime import datetime, timezone
from html import escape
from pathlib import Path

import httpx

REPO = "mohammedok/studyseat-esof401"


def render(presenter, runs):
    rows = []
    with httpx.Client(base_url=f"https://api.github.com/repos/{REPO}/actions/", timeout=20) as client:
        for run_id in runs:
            run = client.get(f"runs/{run_id}").raise_for_status().json()
            job = client.get(f"runs/{run_id}/jobs").raise_for_status().json()["jobs"][0]
            stages = {item["name"].split()[0]: item["conclusion"] for item in job["steps"]}
            cells = ""
            for label in ["Build", "Test", "Package", "Deploy", "Publish"]:
                status = escape(stages.get(label) or "waiting")
                cells += f'<td class="{status}">{status}</td>'
            rows.append(f'<tr><td><a href="{escape(job["html_url"])}">#{run["run_number"]}</a></td>'
                        f'<td>{escape(run["head_branch"])}</td><td>{run["head_sha"][:7]}</td>{cells}</tr>')
    timestamp = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    return """<!doctype html><html lang="en"><meta charset="utf-8"><title>StudySeat delivery</title>
    <style>body{margin:24px;color:#152b34;font:20px system-ui}h1{font-size:30px;margin:0}
    header{display:flex;align-items:center;justify-content:space-between}
    table{border-collapse:collapse;width:100%;text-align:left;margin:18px 0}
    td,th{border-bottom:1px solid #bccfd2;padding:12px 9px}th{background:#163c47;color:white}
    a{color:#175299}.success{color:#076348}.failure{color:#af2323;font-weight:bold}
    footer,.skipped{color:#536575}footer{font-size:17px}</style>""" + f"""
    <header><h1>StudySeat delivery</h1><strong>{escape(presenter)}</strong></header>
    <table><tr><th>Run</th><th>Branch</th><th>Commit</th><th>Build</th><th>Test</th>
    <th>Package</th><th>Deploy</th><th>Publish</th></tr>{''.join(rows)}</table>
    <footer>GitHub Actions API for {REPO} &nbsp; &nbsp; Retrieved {timestamp}</footer></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=int)
    parser.add_argument("--presenter", default="ESOF401")
    args = parser.parse_args()
    output = Path(__file__).resolve().parents[1] / "output" / "delivery.html"
    output.parent.mkdir(exist_ok=True)
    output.write_text(render(args.presenter, args.runs), encoding="utf-8")
    print(output)
