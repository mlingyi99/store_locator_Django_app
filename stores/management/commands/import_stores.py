from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from stores.importer import CsvImportError, import_stores_from_csv


class Command(BaseCommand):
    help = "Import stores from a CSV file."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", help="Path to stores CSV file.")

    def handle(self, *args, **options):
        path = Path(options["csv_path"])
        if not path.exists():
            raise CommandError(f"CSV file not found: {path}")

        try:
            with path.open("r", encoding="utf-8-sig") as file_obj:
                report = import_stores_from_csv(file_obj)
        except CsvImportError as exc:
            raise CommandError(str(exc)) from exc

        if report["failed"]:
            self.stdout.write(self.style.ERROR("CSV import failed; transaction rolled back."))
            for failure in report["failed"][:10]:
                self.stdout.write(self.style.ERROR(f"Row {failure['row']}: {failure['error']}"))
            return

        self.stdout.write(self.style.SUCCESS("CSV import completed."))
        self.stdout.write(f"Total: {report['total_rows']}")
        self.stdout.write(f"Created: {report['created']}")
        self.stdout.write(f"Updated: {report['updated']}")
