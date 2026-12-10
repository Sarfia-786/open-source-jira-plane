from zipfile import ZIP_DEFLATED, ZipFile

from .formats import WRITERS
from .rows import issue_rows


def write_archive(output, export, multiple):
    project_ids = export.project or []
    groups = (
        ((pk, [pk]) for pk in project_ids)
        if multiple
        else [(export.workspace_id, project_ids)]
    )
    writer = WRITERS[export.provider]
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for key, projects in groups:
            with archive.open(
                f"{key}.{export.provider}", "w", force_zip64=True
            ) as member:
                writer(member, issue_rows(export, projects))
    output.seek(0)
