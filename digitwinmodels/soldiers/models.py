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
class Taxonomy(models.Model):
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
    trial = models.ForeignKey(
        "Trial",
        on_delete=models.CASCADE,
        help_text="Trial"
    )
    tax = models.ForeignKey(
        "Taxonomy",
        on_delete=models.CASCADE,
        help_text="Which taxonomy leaf (e.g., 'BMI', 'BodyHeight')."
    )
    is_predicted = models.BooleanField(
        default=False,
        help_text="Whether this value was user-specified or predicted by ML."
    )
    value = models.FloatField(
        help_text="The measured or predicted value."
    )
    def __str__(self):
        return "{self.label.code} = {self.value} (Subject {self.subject_id})"

class Trial(models.Model):
    subject = models.ForeignKey(
        "Subject",
        on_delete=models.CASCADE,
        help_text="The subject this measurement made on."
    )
    measurement = models.TextField()
    datetime = models.DateTimeField(
        help_text="When this measurement was first recorded."
    )

"""
This table is for storing movement data, for instance a vector of
angular frequency, Fourier coefficients and meta data for a running trial.
However, the table also supports any other representation of movement data,
as long as it is a vector.
The data vector is stored as a binary blob, and it can be decoded through
its FK to VectorHeaders table.
"""
class MovementData(models.Model):
    trial = models.ForeignKey(
        "Trial",
        on_delete=models.CASCADE,
        help_text="Trial"
    )

    # Store the serialized dictionary of taxonomies and vector data as a binary field
    taxonomies_vector_data = models.BinaryField(
        help_text="Serialized dictionary of taxonomy IDs and their corresponding vector values."
    )

    def set_vector(self, vector, taxonomies):
        """
        Zips taxonomies with vector_data and stores as a serialized binary object.
        :param vector: List of numerical values (floats or ints)
        :param taxonomies: List of Taxonomy objects
        """
        if len(vector) != len(taxonomies):
            raise ValueError("The length of the vector must match the number of taxonomies.")
        
        # Create a dictionary where each taxonomy's ID is the key and vector value is the value
        taxonomies_vector_dict = dict(zip(taxonomies, vector))
        
        # Serialize the dictionary using pickle
        self.taxonomies_vector_data = pickle.dumps(taxonomies_vector_dict)

    def get_vector(self):
        """
        Retrieve the vector data as a dictionary from the stored serialized binary object.
        :return: Dictionary of taxonomy IDs and corresponding vector values
        """
        # Deserialize the binary field into a dictionary
        return pickle.loads(self.taxonomies_vector_data)

    def save(self, *args, **kwargs):
        """
        Save the MovementData instance, ensuring vector data is properly serialized.
        """
        super().save(*args, **kwargs)

    def __str__(self):
        return f"MovementData for Trial {self.trial.id}"
