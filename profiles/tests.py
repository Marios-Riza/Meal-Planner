from django.test import SimpleTestCase
from .forms import UserProfileForm
class ProfileValidationTests(SimpleTestCase):
    def test_form_rejects_negative_dimensions_and_calorie_target(self):
        for field in ("height","weight","calorie_target"):
            form=UserProfileForm(data={field:-1})
            self.assertFalse(form.is_valid())
            self.assertIn(field,form.errors)
