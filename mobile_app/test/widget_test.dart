import 'package:flutter_test/flutter_test.dart';

import 'package:smart_edu_journal_mobile/main.dart';

void main() {
  testWidgets('renders the student login screen', (WidgetTester tester) async {
    await tester.pumpWidget(const SmartEduApp());

    expect(find.text('SMART EDU JOURNAL'), findsOneWidget);
    expect(find.text('Вход студента'), findsOneWidget);
  });
}
