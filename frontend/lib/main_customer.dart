import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_localizations/flutter_localizations.dart'
    hide GlobalMaterialLocalizations, GlobalCupertinoLocalizations;
import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';

import 'core/router/app_router_customer.dart';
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
      child: YLPayCustomerApp(),
    ),
  );
}

class YLPayCustomerApp extends ConsumerWidget {
  const YLPayCustomerApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(appRouterProviderCustomer);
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
        GlobalWidgetsLocalizations.delegate,
      ],
      supportedLocales: const [
        Locale('zh', 'CN'),
        Locale('en', 'US'),
      ],
      locale: const Locale('zh', 'CN'),
    );
  }
}