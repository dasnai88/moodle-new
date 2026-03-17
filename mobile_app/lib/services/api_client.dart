import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config/app_config.dart';
import '../models/api_models.dart';

class ApiException implements Exception {
  const ApiException(this.message);

  final String message;

  @override
  String toString() => message;
}

class ApiClient {
  ApiClient({
    String? baseUrl,
    http.Client? httpClient,
  })  : baseUrl =
            (baseUrl ?? AppConfig.apiBaseUrl).replaceFirst(RegExp(r'/$'), ''),
        _httpClient = httpClient ?? http.Client();

  final String baseUrl;
  final http.Client _httpClient;

  Future<TokenPair> login(String email, String password) async {
    final data = await _request(
      'POST',
      '/auth/login',
      body: {
        'email': email,
        'password': password,
      },
    );
    return TokenPair.fromJson(data);
  }

  Future<TokenPair> moodleLogin(
    String username,
    String password, {
    required String role,
  }) async {
    final data = await _request(
      'POST',
      '/auth/moodle/login',
      body: {
        'username': username,
        'password': password,
        'role': role,
      },
    );
    return TokenPair.fromJson(data);
  }

  Future<StudentProfile> getProfile(String token) async {
    final data = await _request('GET', '/student/profile', token: token);
    return StudentProfile.fromJson(data);
  }

  Future<StudentBootstrap> getBootstrap(String token) async {
    final data = await _request('GET', '/student/bootstrap', token: token);
    return StudentBootstrap.fromJson(data as Map<String, dynamic>);
  }

  Future<List<StudentCourse>> getCourses(String token) async {
    final data = await _request('GET', '/student/courses', token: token);
    return (data as List<dynamic>)
        .map((item) => StudentCourse.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<List<StudentHomework>> getHomework(String token) async {
    final data = await _request('GET', '/student/homework', token: token);
    return (data as List<dynamic>)
        .map((item) => StudentHomework.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<List<StudentAttendance>> getAttendance(String token) async {
    final data = await _request('GET', '/student/attendance', token: token);
    return (data as List<dynamic>)
        .map((item) => StudentAttendance.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<List<AppNotification>> getNotifications(String token) async {
    final data = await _request('GET', '/student/notifications', token: token);
    return (data as List<dynamic>)
        .map((item) => AppNotification.fromJson(item as Map<String, dynamic>))
        .toList(growable: false);
  }

  Future<dynamic> _request(
    String method,
    String path, {
    String? token,
    Map<String, dynamic>? body,
  }) async {
    final request = http.Request(method, Uri.parse('$baseUrl$path'));
    request.headers['Accept'] = 'application/json';

    if (token != null && token.isNotEmpty) {
      request.headers['Authorization'] = 'Bearer $token';
    }

    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }

    final streamed = await _httpClient.send(request);
    final response = await http.Response.fromStream(streamed);
    final responseText = utf8.decode(response.bodyBytes);

    dynamic jsonData;
    if (responseText.isNotEmpty) {
      try {
        jsonData = jsonDecode(responseText);
      } on FormatException {
        jsonData = null;
      }
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      final message = jsonData is Map<String, dynamic>
          ? jsonData['detail']?.toString()
          : null;
      final fallbackMessage =
          responseText.isNotEmpty ? responseText : 'HTTP ${response.statusCode}';
      throw ApiException(message ?? fallbackMessage);
    }

    return jsonData;
  }
}
