import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/auth_provider.dart';
import '../utils/formatters.dart';
import '../widgets/glass_card.dart';
import '../widgets/page_shell.dart';
import '../widgets/session_actions.dart';

class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthProvider>(
      builder: (_, auth, __) {
        final profile = auth.profile;

        if (profile == null && auth.isRefreshing) {
          return const Center(child: CircularProgressIndicator());
        }

        return PageShell(
          title: 'Дашборд',
          subtitle: 'Краткий обзор посещаемости, курсов и уведомлений',
          actions: const [SessionActions()],
          child: RefreshIndicator(
            onRefresh: () => context.read<AuthProvider>().refreshData(),
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: [
                if (auth.errorMessage != null) ...[
                  GlassCard(
                    child: Text(
                      auth.errorMessage!,
                      style: const TextStyle(color: Color(0xFFFCA5A5)),
                    ),
                  ),
                  const SizedBox(height: 12),
                ],
                GridView.count(
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  crossAxisCount: 2,
                  crossAxisSpacing: 12,
                  mainAxisSpacing: 12,
                  children: [
                    GlassCard(
                      child: _Metric(
                        title: 'Посещаемость',
                        value:
                            '${profile?.attendancePercent.toStringAsFixed(1) ?? '0'}%',
                        tone: const Color(0xFF67E8F9),
                      ),
                    ),
                    GlassCard(
                      child: _Metric(
                        title: 'Задания',
                        value:
                            '${profile?.homeworkCount ?? auth.homework.length}',
                        tone: const Color(0xFFA78BFA),
                      ),
                    ),
                    GlassCard(
                      child: _Metric(
                        title: 'Курсы',
                        value:
                            '${profile?.coursesCount ?? auth.courses.length}',
                        tone: const Color(0xFF93C5FD),
                      ),
                    ),
                    GlassCard(
                      child: _Metric(
                        title: 'Уведомления',
                        value:
                            '${profile?.notificationsCount ?? auth.notifications.length}',
                        tone: const Color(0xFFF9A8D4),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                if (profile != null) ...[
                  GlassCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          profile.name,
                          style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 18,
                          ),
                        ),
                        const SizedBox(height: 6),
                        Text(
                          profile.email,
                          style: const TextStyle(color: Color(0xFFA8B5FF)),
                        ),
                        const SizedBox(height: 8),
                        Text(
                          profile.groupName == null
                              ? 'Группа пока не назначена.'
                              : 'Группа: ${profile.groupName}',
                        ),
                        if (profile.telegramId != null &&
                            profile.telegramId!.isNotEmpty) ...[
                          const SizedBox(height: 4),
                          Text(
                            'Telegram привязан: ${profile.telegramId}',
                            style: const TextStyle(color: Color(0xFF67E8F9)),
                          ),
                        ],
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                ],
                if (auth.homework.isNotEmpty) ...[
                  GlassCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Последние задания',
                          style: TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 17,
                          ),
                        ),
                        const SizedBox(height: 8),
                        for (final item in auth.homework.take(3)) ...[
                          Text(item.title),
                          const SizedBox(height: 2),
                          Text(
                            '${item.courseName} · ${formatDateTime(item.createdAt)}',
                            style: const TextStyle(color: Color(0xFFA8B5FF)),
                          ),
                          const SizedBox(height: 8),
                        ],
                      ],
                    ),
                  ),
                  const SizedBox(height: 12),
                ],
                if (auth.notifications.isNotEmpty)
                  GlassCard(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Последние уведомления',
                          style: TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 17,
                          ),
                        ),
                        const SizedBox(height: 8),
                        for (final item in auth.notifications.take(3)) ...[
                          Text(item.message),
                          const SizedBox(height: 2),
                          Text(
                            formatDateTime(item.createdAt),
                            style: const TextStyle(color: Color(0xFFA8B5FF)),
                          ),
                          const SizedBox(height: 8),
                        ],
                      ],
                    ),
                  ),
              ],
            ),
          ),
        );
      },
    );
  }
}

class _Metric extends StatelessWidget {
  const _Metric({
    required this.title,
    required this.value,
    required this.tone,
  });

  final String title;
  final String value;
  final Color tone;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(title, style: const TextStyle(color: Color(0xFFA8B5FF))),
        Text(
          value,
          style: TextStyle(
            fontSize: 30,
            fontWeight: FontWeight.bold,
            color: tone,
          ),
        ),
      ],
    );
  }
}
