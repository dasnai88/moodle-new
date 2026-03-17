import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';

ThemeData buildDarkNeonTheme() {
  const base = Color(0xFF09111D);
  const panel = Color(0xFF122033);
  const accentPrimary = Color(0xFFFF7A59);
  const accentSecondary = Color(0xFF7BE0D6);
  const accentHighlight = Color(0xFFFFD08A);

  final textTheme =
      GoogleFonts.spaceGroteskTextTheme(ThemeData.dark().textTheme);

  return ThemeData(
    brightness: Brightness.dark,
    scaffoldBackgroundColor: base,
    textTheme: textTheme,
    colorScheme: const ColorScheme.dark(
      primary: accentPrimary,
      secondary: accentSecondary,
      surface: panel,
    ),
    appBarTheme: AppBarTheme(
      backgroundColor: Colors.transparent,
      elevation: 0,
      titleTextStyle: textTheme.titleLarge
          ?.copyWith(fontWeight: FontWeight.w700, color: Colors.white),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: const Color(0xAA0E1A2A),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(18),
        borderSide: const BorderSide(color: Color(0x336B92A8)),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(18),
        borderSide: const BorderSide(color: Color(0x336B92A8)),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(18),
        borderSide: const BorderSide(color: accentSecondary),
      ),
      labelStyle: textTheme.bodyMedium?.copyWith(
        color: const Color(0xFFB2C3D3),
      ),
      hintStyle: textTheme.bodyMedium?.copyWith(
        color: const Color(0xFF6E8091),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: const Color(0xE6122033),
      indicatorColor: const Color(0x26FF7A59),
      labelTextStyle: WidgetStateProperty.all(
        const TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
      ),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: accentPrimary,
        foregroundColor: Colors.white,
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 13),
        shadowColor: accentPrimary.withValues(alpha: 0.22),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
      ),
    ),
    chipTheme: ChipThemeData(
      backgroundColor: const Color(0xFF122033),
      selectedColor: accentHighlight.withValues(alpha: 0.18),
      disabledColor: const Color(0xFF122033),
      side: const BorderSide(color: Color(0x33586F81)),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      labelStyle: textTheme.bodySmall?.copyWith(color: Colors.white),
      secondaryLabelStyle: textTheme.bodySmall?.copyWith(color: Colors.white),
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
    ),
  );
}
