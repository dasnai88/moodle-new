class TokenPair {
  TokenPair({
    required this.accessToken,
    required this.refreshToken,
    required this.tokenType,
  });

  final String accessToken;
  final String refreshToken;
  final String tokenType;

  factory TokenPair.fromJson(Map<String, dynamic> json) {
    return TokenPair(
      accessToken: json['access_token'] as String? ?? '',
      refreshToken: json['refresh_token'] as String? ?? '',
      tokenType: json['token_type'] as String? ?? 'bearer',
    );
  }
}

class StudentProfile {
  StudentProfile({
    required this.id,
    required this.name,
    required this.email,
    required this.groupId,
    required this.groupName,
    required this.telegramId,
    required this.coursesCount,
    required this.homeworkCount,
    required this.attendancePercent,
    required this.notificationsCount,
    required this.assistantCoursesCount,
  });

  final int id;
  final String name;
  final String email;
  final int? groupId;
  final String? groupName;
  final String? telegramId;
  final int coursesCount;
  final int homeworkCount;
  final double attendancePercent;
  final int notificationsCount;
  final int assistantCoursesCount;

  factory StudentProfile.fromJson(Map<String, dynamic> json) {
    return StudentProfile(
      id: json['id'] as int,
      name: json['name'] as String? ?? '',
      email: json['email'] as String? ?? '',
      groupId: json['group_id'] as int?,
      groupName: json['group_name'] as String?,
      telegramId: json['telegram_id'] as String?,
      coursesCount: json['courses_count'] as int? ?? 0,
      homeworkCount: json['homework_count'] as int? ?? 0,
      attendancePercent: (json['attendance_percent'] as num?)?.toDouble() ?? 0,
      notificationsCount: json['notifications_count'] as int? ?? 0,
      assistantCoursesCount: json['assistant_courses_count'] as int? ?? 0,
    );
  }
}

class StudentCourse {
  StudentCourse({
    required this.id,
    required this.name,
    required this.teacherId,
    required this.teacherName,
    required this.moodleId,
    required this.groupId,
    required this.groupName,
  });

  final int id;
  final String name;
  final int teacherId;
  final String? teacherName;
  final String? moodleId;
  final int? groupId;
  final String? groupName;

  factory StudentCourse.fromJson(Map<String, dynamic> json) {
    return StudentCourse(
      id: json['id'] as int,
      name: json['name'] as String? ?? '',
      teacherId: json['teacher_id'] as int? ?? 0,
      teacherName: json['teacher_name'] as String?,
      moodleId: json['moodle_id'] as String?,
      groupId: json['group_id'] as int?,
      groupName: json['group_name'] as String?,
    );
  }
}

class StudentAttendance {
  StudentAttendance({
    required this.id,
    required this.studentId,
    required this.courseId,
    required this.courseName,
    required this.date,
    required this.status,
  });

  final int id;
  final int studentId;
  final int courseId;
  final String courseName;
  final DateTime date;
  final String status;

  factory StudentAttendance.fromJson(Map<String, dynamic> json) {
    return StudentAttendance(
      id: json['id'] as int,
      studentId: json['student_id'] as int? ?? 0,
      courseId: json['course_id'] as int? ?? 0,
      courseName: json['course_name'] as String? ?? '',
      date: DateTime.parse(json['date'] as String),
      status: json['status'] as String? ?? 'unknown',
    );
  }
}

class StudentHomework {
  StudentHomework({
    required this.id,
    required this.courseId,
    required this.courseName,
    required this.title,
    required this.description,
    required this.fileUrl,
    required this.createdAt,
    required this.submissionId,
    required this.submissionFileUrl,
    required this.submittedAt,
    required this.grade,
    required this.feedback,
    required this.gradedAt,
  });

  final int id;
  final int courseId;
  final String courseName;
  final String title;
  final String description;
  final String? fileUrl;
  final DateTime createdAt;
  final int? submissionId;
  final String? submissionFileUrl;
  final DateTime? submittedAt;
  final double? grade;
  final String? feedback;
  final DateTime? gradedAt;

  bool get isSubmitted => submissionId != null;
  bool get hasServerAttachment => fileUrl != null && fileUrl!.isNotEmpty;

  factory StudentHomework.fromJson(Map<String, dynamic> json) {
    return StudentHomework(
      id: json['id'] as int,
      courseId: json['course_id'] as int? ?? 0,
      courseName: json['course_name'] as String? ?? '',
      title: json['title'] as String? ?? '',
      description: json['description'] as String? ?? '',
      fileUrl: json['file_url'] as String?,
      createdAt: DateTime.parse(json['created_at'] as String),
      submissionId: json['submission_id'] as int?,
      submissionFileUrl: json['submission_file_url'] as String?,
      submittedAt: json['submitted_at'] != null
          ? DateTime.parse(json['submitted_at'] as String)
          : null,
      grade: (json['grade'] as num?)?.toDouble(),
      feedback: json['feedback'] as String?,
      gradedAt: json['graded_at'] != null
          ? DateTime.parse(json['graded_at'] as String)
          : null,
    );
  }
}

class AppNotification {
  AppNotification({
    required this.id,
    required this.userId,
    required this.message,
    required this.createdAt,
  });

  final int id;
  final int userId;
  final String message;
  final DateTime createdAt;

  factory AppNotification.fromJson(Map<String, dynamic> json) {
    return AppNotification(
      id: json['id'] as int,
      userId: json['user_id'] as int? ?? 0,
      message: json['message'] as String? ?? '',
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

class StudentBootstrap {
  StudentBootstrap({
    required this.profile,
    required this.courses,
    required this.homework,
    required this.attendance,
    required this.notifications,
  });

  final StudentProfile profile;
  final List<StudentCourse> courses;
  final List<StudentHomework> homework;
  final List<StudentAttendance> attendance;
  final List<AppNotification> notifications;

  factory StudentBootstrap.fromJson(Map<String, dynamic> json) {
    return StudentBootstrap(
      profile: StudentProfile.fromJson(
        json['profile'] as Map<String, dynamic>? ?? const {},
      ),
      courses: (json['courses'] as List<dynamic>? ?? const [])
          .map((item) => StudentCourse.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
      homework: (json['homework'] as List<dynamic>? ?? const [])
          .map((item) => StudentHomework.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
      attendance: (json['attendance'] as List<dynamic>? ?? const [])
          .map(
            (item) => StudentAttendance.fromJson(item as Map<String, dynamic>),
          )
          .toList(growable: false),
      notifications: (json['notifications'] as List<dynamic>? ?? const [])
          .map((item) => AppNotification.fromJson(item as Map<String, dynamic>))
          .toList(growable: false),
    );
  }
}
