import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/auth_provider.dart';
import '../utils/formatters.dart';
import '../widgets/glass_card.dart';
import '../widgets/page_shell.dart';
import '../widgets/session_actions.dart';

class AttendanceScreen extends StatelessWidget {
  const AttendanceScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthProvider>(
      builder: (_, auth, __) {
        final rows = auth.attendance;

        return PageShell(
          title: 'Посещаемость',
          subtitle: 'История посещаемости по вашим курсам',
          actions: const [SessionActions()],
          child: RefreshIndicator(
            onRefresh: () => context.read<AuthProvider>().refreshData(),
            child: rows.isEmpty
                ? ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    children: const [
                      SizedBox(height: 120),
                      Center(
                        child: Text(
                          'Записей посещаемости пока нет',
                          style: TextStyle(color: Color(0xFFA8B5FF)),
                        ),
                      ),
                    ],
                  )
                : ListView.separated(
                    physics: const AlwaysScrollableScrollPhysics(),
                    itemCount: rows.length,
                    separatorBuilder: (_, __) => const SizedBox(height: 10),
                    itemBuilder: (_, i) {
                      final item = rows[i];
                      final tone = _statusColor(item.status);

                      return GlassCard(
                        child: Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    item.courseName,
                                    style: const TextStyle(
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                  const SizedBox(height: 4),
                                  Text(
                                    formatDate(item.date),
                                    style: const TextStyle(
                                      color: Color(0xFFA8B5FF),
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 10,
                                vertical: 5,
                              ),
                              decoration: BoxDecoration(
                                color: tone.withValues(alpha: 0.17),
                                borderRadius: BorderRadius.circular(12),
                                border: Border.all(
                                  color: tone.withValues(alpha: 0.55),
                                ),
                              ),
                              child: Text(
                                formatStatusLabel(item.status),
                                style: TextStyle(
                                  color: tone,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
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

  Color _statusColor(String status) {
    return switch (status) {
      'present' => const Color(0xFF67E8F9),
      'late' => const Color(0xFFF9A8D4),
      'absent' => const Color(0xFFFCA5A5),
      _ => const Color(0xFFA8B5FF),
    };
  }
}
