import 'package:flutter/material.dart';

import '../models/api_models.dart';
import '../services/api_client.dart';

class AuthProvider extends ChangeNotifier {
  AuthProvider({ApiClient? apiClient}) : _apiClient = apiClient ?? ApiClient();

  final ApiClient _apiClient;

  bool _isLoggedIn = false;
  bool _isAuthenticating = false;
  bool _isRefreshing = false;
  String _token = '';
  String? _errorMessage;
  StudentProfile? _profile;
  List<StudentCourse> _courses = const [];
  List<StudentHomework> _homework = const [];
  List<StudentAttendance> _attendance = const [];
  List<AppNotification> _notifications = const [];

  bool get isLoggedIn => _isLoggedIn;
  bool get isAuthenticating => _isAuthenticating;
  bool get isRefreshing => _isRefreshing;
  String get token => _token;
  String get apiBaseUrl => _apiClient.baseUrl;
  String? get errorMessage => _errorMessage;
  StudentProfile? get profile => _profile;
  List<StudentCourse> get courses => List.unmodifiable(_courses);
  List<StudentHomework> get homework => List.unmodifiable(_homework);
  List<StudentAttendance> get attendance => List.unmodifiable(_attendance);
  List<AppNotification> get notifications => List.unmodifiable(_notifications);

  Future<void> login(
    String identifier,
    String password, {
    required bool useMoodle,
  }) async {
    _isAuthenticating = true;
    _errorMessage = null;
    notifyListeners();

    try {
      final tokens = useMoodle
          ? await _apiClient.moodleLogin(identifier, password, role: 'student')
          : await _apiClient.login(identifier, password);

      await _loadStudentState(tokens.accessToken);

      _token = tokens.accessToken;
      _isLoggedIn = true;
    } on ApiException catch (exc) {
      _resetState();
      _errorMessage = exc.message;
    } catch (exc) {
      _resetState();
      _errorMessage = exc.toString();
    } finally {
      _isAuthenticating = false;
      notifyListeners();
    }
  }

  Future<void> refreshData() async {
    if (!_isLoggedIn || _token.isEmpty || _isRefreshing) {
      return;
    }

    _isRefreshing = true;
    _errorMessage = null;
    notifyListeners();

    try {
      await _loadStudentState(_token);
    } on ApiException catch (exc) {
      _errorMessage = exc.message;
    } catch (exc) {
      _errorMessage = exc.toString();
    } finally {
      _isRefreshing = false;
      notifyListeners();
    }
  }

  void logout() {
    _resetState();
    notifyListeners();
  }

  Future<void> _loadStudentState(String token) async {
    final bootstrap = await _apiClient.getBootstrap(token);
    _profile = bootstrap.profile;
    _courses = bootstrap.courses;
    _homework = bootstrap.homework;
    _attendance = bootstrap.attendance;
    _notifications = bootstrap.notifications;
  }

  void _resetState() {
    _isLoggedIn = false;
    _token = '';
    _profile = null;
    _courses = const [];
    _homework = const [];
    _attendance = const [];
    _notifications = const [];
  }
}
