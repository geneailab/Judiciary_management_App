from rest_framework import serializers
from .models import Court, CourtRoom, JudgeAssignment, CourtRegistry
from accounts.serializers import UserSerializer

class CourtSerializer(serializers.ModelSerializer):
    class Meta:
        model = Court
        fields = '__all__'

class CourtRoomSerializer(serializers.ModelSerializer):
    court = CourtSerializer(read_only=True)
    court_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = CourtRoom
        fields = '__all__'

class JudgeAssignmentSerializer(serializers.ModelSerializer):
    judge = UserSerializer(read_only=True)
    court = CourtSerializer(read_only=True)
    judge_id = serializers.IntegerField(write_only=True)
    court_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = JudgeAssignment
        fields = '__all__'

class CourtRegistrySerializer(serializers.ModelSerializer):
    court = CourtSerializer(read_only=True)
    registrar = UserSerializer(read_only=True)
    deputy_registrar = UserSerializer(read_only=True)
    court_id = serializers.IntegerField(write_only=True)
    registrar_id = serializers.IntegerField(write_only=True)
    deputy_registrar_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = CourtRegistry
        fields = '__all__'
