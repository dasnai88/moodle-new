import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/auth_provider.dart';
import '../widgets/glass_card.dart';
import '../widgets/page_shell.dart';
import '../widgets/session_actions.dart';

class CoursesScreen extends StatelessWidget {
  const CoursesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthProvider>(
      builder: (_, auth, __) {
        final courses = auth.courses;

        return PageShell(
          title: 'Курсы',
          subtitle: 'Актуальные дисциплины из вашего студенческого аккаунта',
          actions: const [SessionActions()],
          child: RefreshIndicator(
            onRefresh: () => context.read<AuthProvider>().refreshData(),
            child: courses.isEmpty
                ? ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    children: const [
                      SizedBox(height: 120),
                      Center(
                        child: Text(
                          'Курсы пока не появились',
                          style: TextStyle(color: Color(0xFFA8B5FF)),
                        ),
                      ),
                    ],
                  )
                : ListView.separated(
                    physics: const AlwaysScrollableScrollPhysics(),
                    itemCount: courses.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 10),
                    itemBuilder: (_, i) {
                      final course = courses[i];
                      return GlassCard(
                        child: Row(
                          children: [
                            Container(
                              width: 44,
                              height: 44,
                              decoration: BoxDecoration(
                                color: const Color(0x334F7CFF),
                                borderRadius: BorderRadius.circular(12),
                              ),
                              child: const Icon(
                                Icons.menu_book,
                                color: Color(0xFF7DD3FC),
                              ),
                            ),
                            const SizedBox(width: 12),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    course.name,
                                    style: const TextStyle(
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    course.teacherName == null
                                        ? 'Преподаватель не назначен'
                                        : 'Преподаватель: ${course.teacherName}',
                                    style: const TextStyle(
                                      color: Color(0xFFA8B5FF),
                                      fontSize: 12,
                                    ),
                                  ),
                                  if (course.groupName != null) ...[
                                    const SizedBox(height: 2),
                                    Text(
                                      'Группа: ${course.groupName}',
                                      style: const TextStyle(
                                        color: Color(0xFFA8B5FF),
                                        fontSize: 12,
                                      ),
                                    ),
                                  ],
                                ],
                              ),
                            ),
                            if (course.moodleId != null &&
                                course.moodleId!.isNotEmpty)
                              const Icon(
                                Icons.cloud_done_outlined,
                                color: Color(0xFF67E8F9),
                              ),
                          ],
                        ),
                      );
                    },
                  ),
          ),
        );
      },
    );
  }
}
