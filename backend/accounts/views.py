from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class CampusTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        data["username"] = self.user.get_username()
        data["is_staff"] = self.user.is_staff
        return data
