from rest_framework import generics, permissions
from django_filters.rest_framework import DjangoFilterBackend
from .models import Court, CourtRoom, JudgeAssignment, CourtRegistry
from .serializers import (
    CourtSerializer, CourtRoomSerializer, 
    JudgeAssignmentSerializer, CourtRegistrySerializer
)

class CourtListCreateView(generics.ListCreateAPIView):
    queryset = Court.objects.all()
    serializer_class = CourtSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['court_type', 'court_level', 'location', 'is_active']
    search_fields = ['name', 'location']

class CourtDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Court.objects.all()
    serializer_class = CourtSerializer
    permission_classes = [permissions.IsAuthenticated]

class CourtRoomListCreateView(generics.ListCreateAPIView):
    queryset = CourtRoom.objects.all()
    serializer_class = CourtRoomSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['court', 'is_available']

class CourtRoomDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = CourtRoom.objects.all()
    serializer_class = CourtRoomSerializer
    permission_classes = [permissions.IsAuthenticated]

class JudgeAssignmentListCreateView(generics.ListCreateAPIView):
    queryset = JudgeAssignment.objects.all()
    serializer_class = JudgeAssignmentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['judge', 'court', 'is_primary']

class JudgeAssignmentDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = JudgeAssignment.objects.all()
    serializer_class = JudgeAssignmentSerializer
    permission_classes = [permissions.IsAuthenticated]

class CourtRegistryListCreateView(generics.ListCreateAPIView):
    queryset = CourtRegistry.objects.all()
    serializer_class = CourtRegistrySerializer
    permission_classes = [permissions.IsAuthenticated]

class CourtRegistryDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = CourtRegistry.objects.all()
    serializer_class = CourtRegistrySerializer
    permission_classes = [permissions.IsAuthenticated]
