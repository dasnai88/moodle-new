import 'dart:ui';

import 'package:flutter/material.dart';

class GlassCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final BorderRadiusGeometry borderRadius;

  const GlassCard(
      {super.key,
      required this.child,
      this.padding = const EdgeInsets.all(16),
      this.borderRadius = const BorderRadius.all(Radius.circular(26))});

  @override
  Widget build(BuildContext context) {
    return ClipRRect(
      borderRadius: borderRadius,
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 18, sigmaY: 18),
        child: Container(
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              colors: [Color(0xDD132133), Color(0xC40C1828)],
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
            ),
            borderRadius: borderRadius,
            border: Border.all(color: const Color(0x336B92A8)),
            boxShadow: const [
              BoxShadow(
                color: Color(0x44050A14),
                blurRadius: 34,
                offset: Offset(0, 18),
              ),
            ],
          ),
          padding: padding,
          child: child,
        ),
      ),
    );
  }
}
