# myapp/models.py

"""
This is the Django ORM database model definition. The database stores information
about physiological properties that can be used to predict injuries and such, 
and about movements and activities.
It has the following basic tables:
    1. auth_user containing users on the website
    2. Subject defining a subject from which data is originating. This subject
       may or may not be a user of the web site. Non-users are, for instance,
       soldiers from whom the ANSUR data originate. A subject is a web site user
       if its FK to auth_user is not NULL. A user can be anonymized by setting
       the FK in Subject to NULL, thus breaking the link back to the web site
       user ID.
    3. Labels containing designations of data that can be stored in the database.
       The naming of labels has a tree structure reflected in the separation
       of data names by dots, for instance anthro.functional.ANSUR.STATURE.
    4. MeasurementData containing the actual measurement values.
    5. MovementData contains vectors of movement data.
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import pickle

"""
Stores the taxonomy labels and their possible aliases.
The alias field is a list of strings stored in a json structure to
make it open for queries.
"""
class Labels(models.Model):
    code = models.TextField(unique=True, help_text="Unique measurement label.")
    aliases = models.JSONField(
        default=list,
        blank=True,
        help_text="List of alternative names for the label."
    )

    def __str__(self):
        return self.code

"""
Represents an entity (person, user, or external subject) for which we have measurements.
- If 'user' is set, this subject corresponds to a real Django user.
- If 'user' is None, this subject might be external or anonymized.
- 'anonymized_at' records when PII was removed (GDPR compliance).
"""
class Subject(models.Model):
    user = models.OneToOneField(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        help_text="Link to a Django user, if any."
    )
    anonymized_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this subject was anonymized (no longer linked to real PII)."
    )
    birth_date = models.DateField(
        null=True,
        blank=True,
        help_text="Birth date of the subject, if known."
    )
    sex = models.IntegerField(
        null=True,
        blank=True,
        help_text="Man = 1, Woman = 2."
    )

    def anonymize(self):
        self.user = None
        self.anonymized_at = timezone.now()
        self.save()

    def __str__(self):
        if self.anonymized_at:
            return f"Subject {self.pk} (anonymized)"
        elif self.user:
            return f"Subject {self.pk} (User={self.user.username})"
        else:
            return f"Subject {self.pk} (external)"


class MeasurementData(models.Model):
    subject = models.ForeignKey(
        "Subject",
        on_delete=models.CASCADE,
        help_text="The subject (person or anonymous) this measurement belongs to."
    )
    label = models.ForeignKey(
        "Labels",
        on_delete=models.CASCADE,
        help_text="Which measurement label (e.g., 'BMI', 'BodyHeight')."
    )
    value = models.FloatField(
        null=True,
        blank=True,
        help_text="The measured or predicted value."
    )
    is_predicted = models.BooleanField(
        default=True,
        help_text="Whether this value was user-specified or predicted by ML."
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="When this measurement was first recorded."
    )
    age_duration = models.DurationField(
        null=True, blank=True,
        help_text="Duration representing the age of the subject at the time of measurement."
    )
    activity = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        help_text="Description of the activity at the time of measurement, if any."
    )

    def calculate_age_duration(self):
        """
        Calculates age_duration if subject.birth_date is available.
        If birth_date is missing, leaves age_duration as None.
        """
        # Only calculate if a birth_date is available
        if self.subject and self.subject.birth_date and self.created_at:
            self.age_duration = self.created_at - self.subject.birth_date
        else:
            self.age_duration = None

    def save(self, *args, **kwargs):
        # Only calculate age_duration if it's not already set
        if self.age_duration is None:
            self.calculate_age_duration()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.label.code} = {self.value} (Subject {self.subject_id})"


"""
Stores serialized header data (list of strings) for movement vectors. This
has its own table because many vectors in MovementData typically share 
the same header.
"""
class VectorHeaders(models.Model):

    header_data = models.BinaryField(
        help_text="Serialized list of headers for corresponding movement vectors."
    )

    def set_headers(self, headers):
        """
        Serialize and store the headers as a binary blob.
        :param headers: List of strings (header names)
        """
        if not isinstance(headers, list) or not all(isinstance(h, str) for h in headers):
            raise ValueError("Headers must be a list of strings.")
        self.header_data = pickle.dumps(headers)

    def get_headers(self):
        """
        Deserialize and retrieve the list of headers.
        :return: List of strings
        """
        return pickle.loads(self.header_data)

    def __str__(self):
        return f"VectorHeaders ({len(self.get_headers())} headers)"

"""
This table is for storing movement data, for instance a vector of
angular frequency, Fourier coefficients and meta data for a running trial.
However, the table also supports any other representation of movement data,
as long as it is a vector.
The data vector is stored as a binary blob, and it can be decoded through
its FK to VectorHeaders table.
"""
class MovementData(models.Model):
    """
    Stores movement vectors as serialized binary data and links to their headers.
    """
    subject = models.ForeignKey(
        "Subject",
        on_delete=models.CASCADE,
        help_text="The subject this movement data belongs to."
    )
    trial_id = models.CharField(
        max_length=200,
        help_text="Identifier for the trial."
    )
    vector_data = models.BinaryField(
        help_text="Serialized binary data for the movement vector."
    )
    vector_headers = models.ForeignKey(
        "VectorHeaders",
        on_delete=models.CASCADE,
        help_text="Reference to the headers describing this vector."
    )

    def set_vector(self, vector):
        """
        Serialize and store the vector as binary data.
        :param vector: List of numerical values (floats or ints)
        """
        if not isinstance(vector, list) or not all(isinstance(v, (float, int)) for v in vector):
            raise ValueError("Vector must be a list of floats or integers.")
        self.vector_data = pickle.dumps(vector)

    def get_vector(self):
        """
        Deserialize and retrieve the vector.
        :return: List of numerical values
        """
        return pickle.loads(self.vector_data)

    def clean(self):
        """
        Ensure the vector length matches the number of headers.
        """
        vector = self.get_vector()
        headers = self.vector_headers.get_headers()
        if len(vector) != len(headers):
            raise ValueError("The length of the vector must match the number of headers.")

    def save(self, *args, **kwargs):
        """
        Validate data before saving.
        """
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"MovementData: Subject {self.subject_id}, Label {self.label_id}, Trial {self.trial_id}"
