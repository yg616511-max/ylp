import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/features/auth/presentation/pages/login_page.dart';
import 'package:ylpay/features/admin/presentation/pages/dashboard_page.dart';
import 'package:ylpay/features/admin/presentation/pages/user_management_page.dart';
import 'package:ylpay/features/admin/presentation/pages/order_audit_page.dart';
import 'package:ylpay/features/admin/presentation/pages/risk_control_page.dart';
import 'package:ylpay/features/admin/presentation/pages/system_config_page.dart';
import 'package:ylpay/features/settings/presentation/pages/settings_page.dart';
import 'package:ylpay/core/auth/auth_provider.dart';

/// Admin app router provider
final appRouterProviderAdmin = Provider<GoRouter>((ref) {
  final authState = ref.watch(authStateProvider);

  return GoRouter(
    initialLocation: '/dashboard',
    debugLogDiagnostics: true,
    redirect: (context, state) {
      final isLoggedIn = authState.isLoggedIn;
      final isAuthRoute = state.matchedLocation.startsWith('/login');

      // If not logged in and trying to access protected route, redirect to login
      if (!isLoggedIn && !isAuthRoute) {
        return '/login';
      }

      // If logged in and trying to access auth routes, redirect to dashboard
      if (isLoggedIn && isAuthRoute) {
        return '/dashboard';
      }

      // Check if user has admin role
      if (isLoggedIn && !authState.user!.hasRole('admin')) {
        return '/login'; // Redirect non-admin users
      }

      return null;
    },
    routes: [
      // Auth routes (no auth required)
      GoRoute(
        path: '/login',
        name: 'login',
        builder: (context, state) => const LoginPage(),
      ),

      // Protected admin routes (shell with bottom navigation)
      ShellRoute(
        builder: (context, state, child) => AdminShell(child: child),
        routes: [
          GoRoute(
            path: '/dashboard',
            name: 'dashboard',
            builder: (context, state) => const DashboardPage(),
          ),
          GoRoute(
            path: '/users',
            name: 'users',
            builder: (context, state) => const UserManagementPage(),
          ),
          GoRoute(
            path: '/orders',
            name: 'orders',
            builder: (context, state) => const OrderAuditPage(),
          ),
          GoRoute(
            path: '/risk',
            name: 'risk',
            builder: (context, state) => const RiskControlPage(),
          ),
          GoRoute(
            path: '/config',
            name: 'config',
            builder: (context, state) => const SystemConfigPage(),
          ),
          GoRoute(
            path: '/settings',
            name: 'settings',
            builder: (context, state) => const SettingsPage(),
          ),
        ],
      ),
    ],
    errorBuilder: (context, state) => Scaffold(
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.error_outline, size: 64, color: Colors.grey),
            const SizedBox(height: 16),
            Text(
              '页面未找到',
              style: Theme.of(context).textTheme.headlineSmall,
            ),
            const SizedBox(height: 8),
            Text(
              state.error.toString(),
              style: Theme.of(context).textTheme.bodyMedium?.copyWith(color: Colors.grey),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 24),
            FilledButton(
              onPressed: () => context.go('/dashboard'),
              child: const Text('返回控制台'),
            ),
          ],
        ),
      ),
    ),
  );
});

/// Admin shell with bottom navigation
class AdminShell extends ConsumerWidget {
  final Widget child;

  const AdminShell({super.key, required this.child});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final currentRoute = GoRouterState.of(context).matchedLocation;

    int getCurrentIndex() {
      if (currentRoute.startsWith('/dashboard')) return 0;
      if (currentRoute.startsWith('/users')) return 1;
      if (currentRoute.startsWith('/orders')) return 2;
      if (currentRoute.startsWith('/risk')) return 3;
      if (currentRoute.startsWith('/config')) return 4;
      if (currentRoute.startsWith('/settings')) return 5;
      return 0;
    }

    final currentIndex = getCurrentIndex();

    return Scaffold(
      body: child,
      bottomNavigationBar: NavigationBar(
        selectedIndex: currentIndex,
        onDestinationSelected: (index) {
          switch (index) {
            case 0:
              context.go('/dashboard');
              break;
            case 1:
              context.go('/users');
              break;
            case 2:
              context.go('/orders');
              break;
            case 3:
              context.go('/risk');
              break;
            case 4:
              context.go('/config');
              break;
            case 5:
              context.go('/settings');
              break;
          }
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard),
            label: '控制台',
          ),
          NavigationDestination(
            icon: Icon(Icons.people_outline),
            selectedIcon: Icon(Icons.people),
            label: '用户管理',
          ),
          NavigationDestination(
            icon: Icon(Icons.assignment_outlined),
            selectedIcon: Icon(Icons.assignment),
            label: '订单审核',
          ),
          NavigationDestination(
            icon: Icon(Icons.security_outlined),
            selectedIcon: Icon(Icons.security),
            label: '风控中心',
          ),
          NavigationDestination(
            icon: Icon(Icons.tune_outlined),
            selectedIcon: Icon(Icons.tune),
            label: '系统配置',
          ),
          NavigationDestination(
            icon: Icon(Icons.settings_outlined),
            selectedIcon: Icon(Icons.settings),
            label: '设置',
          ),
        ],
      ),
    );
  }
}