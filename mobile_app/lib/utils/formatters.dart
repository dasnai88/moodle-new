String formatDate(DateTime value) {
  final local = value.toLocal();
  return '${_twoDigits(local.day)}.${_twoDigits(local.month)}.${local.year}';
}

String formatDateTime(DateTime value) {
  final local = value.toLocal();
  return '${formatDate(local)} ${_twoDigits(local.hour)}:${_twoDigits(local.minute)}';
}

String formatStatusLabel(String value) {
  return switch (value) {
    'present' => 'Присутствовал',
    'absent' => 'Отсутствовал',
    'late' => 'Опоздал',
    _ => value,
  };
}

String _twoDigits(int value) => value.toString().padLeft(2, '0');
