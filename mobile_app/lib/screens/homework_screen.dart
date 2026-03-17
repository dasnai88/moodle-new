import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/auth_provider.dart';
import '../utils/formatters.dart';
import '../widgets/glass_card.dart';
import '../widgets/page_shell.dart';
import '../widgets/session_actions.dart';

class HomeworkScreen extends StatelessWidget {
  const HomeworkScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthProvider>(
      builder: (_, auth, __) {
        final homework = auth.homework;

        return PageShell(
          title: 'Домашние задания',
          subtitle: 'Задания, отправки и оценки',
          actions: const [SessionActions()],
          child: RefreshIndicator(
            onRefresh: () => context.read<AuthProvider>().refreshData(),
            child: homework.isEmpty
                ? ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    children: const [
                      SizedBox(height: 120),
                      Center(
                        child: Text(
                          'Заданий пока нет',
                          style: TextStyle(color: Color(0xFFA8B5FF)),
                        ),
                      ),
                    ],
                  )
                : ListView.separated(
                    physics: const AlwaysScrollableScrollPhysics(),
                    itemCount: homework.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 10),
                    itemBuilder: (_, i) {
                      final item = homework[i];
                      return GlassCard(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Expanded(
                                  child: Text(
                                    item.title,
                                    style: const TextStyle(
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                ),
                                _HomeworkBadge(
                                  label: item.isSubmitted
                                      ? 'Отправлено'
                                      : 'Ожидает',
                                  color: item.isSubmitted
                                      ? const Color(0xFF67E8F9)
                                      : const Color(0xFFF9A8D4),
                                ),
                              ],
                            ),
                            const SizedBox(height: 8),
                            Text(
                              item.courseName,
                              style: const TextStyle(color: Color(0xFFA8B5FF)),
                            ),
                            const SizedBox(height: 8),
                            Text(item.description),
                            const SizedBox(height: 10),
                            Text(
                              'Создано: ${formatDateTime(item.createdAt)}',
                              style: const TextStyle(
                                color: Color(0xFFA8B5FF),
                                fontSize: 12,
                              ),
                            ),
                            if (item.grade != null) ...[
                              const SizedBox(height: 6),
                              Text(
                                'Оценка: ${item.grade}',
                                style: const TextStyle(
                                  color: Color(0xFF67E8F9),
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ],
                            if (item.feedback != null &&
                                item.feedback!.trim().isNotEmpty) ...[
                              const SizedBox(height: 6),
                              Text(
                                'Комментарий: ${item.feedback}',
                                style: const TextStyle(
                                  color: Color(0xFFA8B5FF),
                                ),
                              ),
                            ],
                            if (item.hasServerAttachment) ...[
                              const SizedBox(height: 8),
                              const Text(
                                'Файл есть на сервере. Публичная загрузка из backend пока не реализована.',
                                style: TextStyle(
                                  color: Color(0xFF9AA9F8),
                                  fontSize: 12,
                                ),
                              ),
                            ],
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

class _HomeworkBadge extends StatelessWidget {
  const _HomeworkBadge({
    required this.label,
    required this.color,
  });

  final String label;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.16),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.4)),
      ),
      child: Text(
        label,
        style: TextStyle(color: color, fontWeight: FontWeight.w600),
      ),
    );
  }
}
