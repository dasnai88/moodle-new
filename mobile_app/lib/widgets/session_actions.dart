import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/auth_provider.dart';

class SessionActions extends StatelessWidget {
  const SessionActions({super.key});

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthProvider>(
      builder: (_, auth, __) {
        return Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            IconButton(
              tooltip: 'Обновить',
              onPressed: auth.isRefreshing
                  ? null
                  : () => context.read<AuthProvider>().refreshData(),
              icon: auth.isRefreshing
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.refresh_rounded),
            ),
            PopupMenuButton<String>(
              tooltip: 'Сеанс',
              onSelected: (value) {
                if (value == 'logout') {
                  context.read<AuthProvider>().logout();
                }
              },
              itemBuilder: (_) => const [
                PopupMenuItem<String>(
                  value: 'logout',
                  child: Text('Выйти'),
                ),
              ],
              icon: const Icon(Icons.more_vert_rounded),
            ),
          ],
        );
      },
    );
  }
}
