import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_localizations/flutter_localizations.dart' as flutter_loc;

import 'core/router/app_router.dart';
import 'core/theme/app_theme.dart' as app_theme;
import 'core/theme/app_theme.dart' show themeModeProvider;
import 'config/app_config.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // Initialize date formatting for Chinese locale
  await initializeDateFormatting('zh_CN', null);

  // Load app configuration
  await AppConfig.initialize();

  runApp(
    const ProviderScope(
      child: YLPayApp(),
    ),
  );
}

class YLPayApp extends ConsumerWidget {
  const YLPayApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(appRouterProvider);
    final themeMode = ref.watch(themeModeProvider);

    return MaterialApp.router(
      title: 'YLPay',
      debugShowCheckedModeBanner: false,
      theme: app_theme.lightTheme,
      darkTheme: app_theme.darkTheme,
      themeMode: themeMode,
      routerConfig: router,
      localizationsDelegates: [
        GlobalMaterialLocalizations.delegate,
        flutter_loc.GlobalWidgetsLocalizations.delegate,
        flutter_loc.GlobalCupertinoLocalizations.delegate,
      ],
      supportedLocales: const [
        Locale('zh', 'CN'),
        Locale('en', 'US'),
      ],
      locale: const Locale('zh', 'CN'),
    );
  }
}