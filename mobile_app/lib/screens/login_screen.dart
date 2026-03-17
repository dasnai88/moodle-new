import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../providers/auth_provider.dart';
import '../widgets/glass_card.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final email = TextEditingController();
  final password = TextEditingController();
  bool useMoodle = true;

  @override
  void dispose() {
    email.dispose();
    password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    await context.read<AuthProvider>().login(
          email.text.trim(),
          password.text,
          useMoodle: useMoodle,
        );
  }

  @override
  Widget build(BuildContext context) {
    return Consumer<AuthProvider>(
      builder: (_, auth, __) {
        return Scaffold(
          body: Container(
            decoration: const BoxDecoration(
              gradient: LinearGradient(
                colors: [
                  Color(0xFF09111D),
                  Color(0xFF102033),
                  Color(0xFF0A1522),
                ],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
            ),
            child: Stack(
              children: [
                Positioned(
                  top: -80,
                  left: -40,
                  child: Container(
                    width: 220,
                    height: 220,
                    decoration: const BoxDecoration(
                      shape: BoxShape.circle,
                      gradient: RadialGradient(
                        colors: [Color(0x33FF7A59), Colors.transparent],
                      ),
                    ),
                  ),
                ),
                Positioned(
                  right: -30,
                  top: 120,
                  child: Container(
                    width: 180,
                    height: 180,
                    decoration: const BoxDecoration(
                      shape: BoxShape.circle,
                      gradient: RadialGradient(
                        colors: [Color(0x2A7BE0D6), Colors.transparent],
                      ),
                    ),
                  ),
                ),
                SafeArea(
                  child: Center(
                    child: SingleChildScrollView(
                      padding: const EdgeInsets.all(20),
                      child: ConstrainedBox(
                        constraints: const BoxConstraints(maxWidth: 440),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Wrap(
                              spacing: 10,
                              runSpacing: 10,
                              children: const [
                                _HeroChip(label: 'Сначала Moodle'),
                                _HeroChip(label: 'Безопасный режим'),
                                _HeroChip(label: 'Telegram готов'),
                              ],
                            ),
                            const SizedBox(height: 18),
                            const Text(
                              'SMART EDU JOURNAL',
                              style: TextStyle(
                                color: Color(0xFF7BE0D6),
                                fontSize: 14,
                                letterSpacing: 1.4,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            const SizedBox(height: 10),
                            const Text(
                              'Вход студента',
                              style: TextStyle(
                                fontSize: 32,
                                height: 1.05,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                            const SizedBox(height: 10),
                            const Text(
                              'Студенческий режим включён по умолчанию. Вход через Moodle прогревает курсы, задания, посещаемость и уведомления одним backend-bootstrap запросом.',
                              style: TextStyle(
                                color: Color(0xFFB2C3D3),
                                fontSize: 14,
                                height: 1.5,
                              ),
                            ),
                            const SizedBox(height: 22),
                            GlassCard(
                              padding: const EdgeInsets.all(22),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Container(
                                    padding: const EdgeInsets.all(6),
                                    decoration: BoxDecoration(
                                      color: const Color(0xFF0D1726),
                                      borderRadius: BorderRadius.circular(20),
                                      border: Border.all(
                                        color: const Color(0x22586F81),
                                      ),
                                    ),
                                    child: Row(
                                      children: [
                                        Expanded(
                                          child: _ModeButton(
                                            label: 'Moodle',
                                            selected: useMoodle,
                                            onTap: auth.isAuthenticating
                                                ? null
                                                : () => setState(() {
                                                      useMoodle = true;
                                                    }),
                                          ),
                                        ),
                                        const SizedBox(width: 8),
                                        Expanded(
                                          child: _ModeButton(
                                            label: 'Локальный вход',
                                            selected: !useMoodle,
                                            onTap: auth.isAuthenticating
                                                ? null
                                                : () => setState(() {
                                                      useMoodle = false;
                                                    }),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                  const SizedBox(height: 18),
                                  Container(
                                    padding: const EdgeInsets.all(14),
                                    decoration: BoxDecoration(
                                      borderRadius: BorderRadius.circular(18),
                                      border: Border.all(
                                        color: const Color(0x22586F81),
                                      ),
                                      color: const Color(0xAA0B1624),
                                    ),
                                    child: Row(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Container(
                                          width: 10,
                                          height: 10,
                                          margin:
                                              const EdgeInsets.only(top: 6),
                                          decoration: const BoxDecoration(
                                            color: Color(0xFFFF7A59),
                                            shape: BoxShape.circle,
                                          ),
                                        ),
                                        const SizedBox(width: 12),
                                        Expanded(
                                          child: Text(
                                            useMoodle
                                                ? 'Рекомендуется: входите под студенческими данными Moodle. Этот режим сохраняет студенческий доступ и не запускает teacher-sync.'
                                                : 'Резервный вариант для локально созданного аккаунта. Используйте его только если Moodle временно недоступен.',
                                            style: const TextStyle(
                                              color: Color(0xFFB2C3D3),
                                              fontSize: 13,
                                              height: 1.45,
                                            ),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ),
                                  const SizedBox(height: 18),
                                  TextField(
                                    controller: email,
                                    enabled: !auth.isAuthenticating,
                                    decoration: InputDecoration(
                                      labelText:
                                          useMoodle ? 'Логин Moodle' : 'Эл. почта',
                                      hintText:
                                          useMoodle ? '248821' : 'name@example.com',
                                    ),
                                    keyboardType: useMoodle
                                        ? TextInputType.text
                                        : TextInputType.emailAddress,
                                  ),
                                  const SizedBox(height: 14),
                                  TextField(
                                    controller: password,
                                    enabled: !auth.isAuthenticating,
                                    obscureText: true,
                                    onSubmitted: (_) => _submit(),
                                    decoration: const InputDecoration(
                                      labelText: 'Пароль',
                                      hintText: 'Введите пароль',
                                    ),
                                  ),
                                  const SizedBox(height: 18),
                                  SizedBox(
                                    width: double.infinity,
                                    child: ElevatedButton(
                                      onPressed: auth.isAuthenticating
                                          ? null
                                          : _submit,
                                      style: ElevatedButton.styleFrom(
                                        padding: const EdgeInsets.symmetric(
                                          vertical: 16,
                                        ),
                                      ),
                                      child: auth.isAuthenticating
                                          ? const SizedBox(
                                              width: 18,
                                              height: 18,
                                              child: CircularProgressIndicator(
                                                strokeWidth: 2,
                                              ),
                                            )
                                          : Text(
                                              useMoodle
                                                  ? 'Открыть студенческое пространство'
                                                  : 'Продолжить с локальным аккаунтом',
                                            ),
                                    ),
                                  ),
                                  if (auth.errorMessage != null) ...[
                                    const SizedBox(height: 14),
                                    Container(
                                      width: double.infinity,
                                      padding: const EdgeInsets.all(14),
                                      decoration: BoxDecoration(
                                        color: const Color(0x26FF6B6B),
                                        borderRadius: BorderRadius.circular(18),
                                        border: Border.all(
                                          color: const Color(0x33FF8E8E),
                                        ),
                                      ),
                                      child: Text(
                                        auth.errorMessage!,
                                        style: const TextStyle(
                                          color: Color(0xFFFFD0D0),
                                          fontSize: 13,
                                          height: 1.45,
                                        ),
                                      ),
                                    ),
                                  ],
                                  const SizedBox(height: 14),
                                  Text(
                                    'API: ${auth.apiBaseUrl}',
                                    style: const TextStyle(
                                      color: Color(0xFF7F93A8),
                                      fontSize: 12,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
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

class _HeroChip extends StatelessWidget {
  const _HeroChip({required this.label});

  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: const Color(0x1AFFFFFF),
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: const Color(0x22586F81)),
      ),
      child: Text(
        label,
        style: const TextStyle(
          color: Color(0xFFE8EEF7),
          fontSize: 12,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}

class _ModeButton extends StatelessWidget {
  const _ModeButton({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final String label;
  final bool selected;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    return AnimatedContainer(
      duration: const Duration(milliseconds: 220),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(16),
        gradient: selected
            ? const LinearGradient(
                colors: [Color(0x33FF7A59), Color(0x227BE0D6)],
              )
            : null,
        color: selected ? const Color(0xFF192638) : Colors.transparent,
      ),
      child: Material(
        color: Colors.transparent,
        child: InkWell(
          borderRadius: BorderRadius.circular(16),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
            child: Center(
              child: Text(
                label,
                textAlign: TextAlign.center,
                style: TextStyle(
                  color: selected
                      ? Colors.white
                      : const Color(0xFF9FB2C4),
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
