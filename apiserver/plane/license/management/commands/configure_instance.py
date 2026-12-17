from django.core.management.base import BaseCommand

from plane.license.models import InstanceConfiguration
from plane.utils.instance_config_variables import SETTINGS, initial_value, stored_fields


class Command(BaseCommand):
    help = "Seed missing instance settings without replacing saved values"

    def handle(self, *args, **options):
        for key in SETTINGS:
            _, created = InstanceConfiguration.objects.get_or_create(
                key=key,
                defaults=stored_fields(key, initial_value(key)),
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Initialized {key}"))
