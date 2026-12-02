"""Refresh the homepage score table from the Mesh paper cohort."""

import json
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent


def score_cell(wins, total):
    percentage = f"{wins / total * 100:.1f}%"
    return (
        f'<td><strong>{percentage}</strong><small>{wins}/{total}</small>'
        f'<span class="bar" aria-hidden="true"><i style="width:{percentage}">'
        '</i></span></td>'
    )


def main():
    scores = json.loads((HERE / "leaderboard.json").read_text())
    rows = []
    for entry in scores["models"]:
        model = escape(entry["model"])
        recovery = score_cell(entry["recovered"], scores["recovery_tasks"])
        improvement = score_cell(
            entry["lower_rmse_than_default"], scores["optimization_tasks"]
        )
        rows.append(f'<tr><th scope="row">{model}</th>{recovery}{improvement}</tr>')
    page = HERE.parent / "docs" / "index.html"
    before, body = page.read_text().split("<tbody>", 1)
    _, after = body.split("</tbody>", 1)
    page.write_text(before + "<tbody>\n" + "\n".join(rows) + "\n</tbody>" + after)


if __name__ == "__main__":
    main()
