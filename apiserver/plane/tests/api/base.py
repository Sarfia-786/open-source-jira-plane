# Third party imports
from rest_framework.test import APITestCase, APIClient

# Module imports
from plane.db.models import User
from django.utils import timezone
from plane.license.models import Instance


class BaseAPITest(APITestCase):
    def setUp(self):
        self.client = APIClient(
            HTTP_USER_AGENT="plane/test", REMOTE_ADDR="10.10.10.10"
        )


class ConfiguredAPITest(BaseAPITest):
    def setUp(self):
        super().setUp()
        self.instance = Instance.objects.create(
            instance_name="Test",
            instance_id="local",
            version="1",
            api_key="test",
            last_checked_at=timezone.now(),
            is_setup_done=True,
        )


class AuthenticatedAPITest(BaseAPITest):
    def setUp(self):
        super().setUp()

        ## Create Dummy User
        self.email = "user@example.com"
        user = User.objects.create(email=self.email)
        user.set_password("user@123")
        user.save()

        # Set user
        self.user = user

        # Set Up User ID
        self.user_id = user.id

        self.client.force_login(user)
