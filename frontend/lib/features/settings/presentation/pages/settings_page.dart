import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_form_builder/flutter_form_builder.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/core/auth/auth_provider.dart';
import 'package:ylpay/core/theme/app_theme.dart' show themeModeProvider;
import 'package:ylpay/shared/widgets/custom_button.dart';

class SettingsPage extends ConsumerWidget {
  const SettingsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final authState = ref.watch(authStateProvider);
    final user = authState.user;
    final themeMode = ref.watch(themeModeProvider);
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: const Text('设置')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // User profile section
          if (user != null) ...[
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Row(
                  children: [
                    CircleAvatar(
                      radius: 30,
                      backgroundColor: theme.colorScheme.primaryContainer,
                      child: Text(
                        user.username.isNotEmpty ? user.username[0].toUpperCase() : 'U',
                        style: theme.textTheme.headlineSmall?.copyWith(
                          color: theme.colorScheme.onPrimaryContainer,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            user.username,
                            style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            user.email,
                            style: theme.textTheme.bodyMedium?.copyWith(
                              color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
                            ),
                          ),
                          if (user.isVerified) ...[
                            const SizedBox(height: 4),
                            Row(
                              children: [
                                Icon(Icons.verified, size: 16, color: theme.colorScheme.primary),
                                const SizedBox(width: 4),
                                Text(
                                  '已实名认证',
                                  style: theme.textTheme.bodySmall?.copyWith(
                                    color: theme.colorScheme.primary,
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                              ],
                            ),
                          ],
                        ],
                      ),
                    ),
                    IconButton(
                      icon: const Icon(Icons.edit),
                      onPressed: () {
                        // TODO: Navigate to edit profile
                      },
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 24),
          ],

          // Account settings
          _SectionHeader(title: '账户设置'),
          _SettingsTile(
            icon: Icons.person_outline,
            title: '个人资料',
            subtitle: '修改昵称、头像等',
            onTap: () {
              // TODO: Navigate to profile
            },
          ),
          _SettingsTile(
            icon: Icons.lock_outline,
            title: '修改密码',
            subtitle: '更新登录密码',
            onTap: () => _showChangePasswordDialog(context),
          ),
          _SettingsTile(
            icon: Icons.security_outlined,
            title: '安全设置',
            subtitle: '两步验证、登录设备管理',
            onTap: () {
              // TODO: Navigate to security settings
            },
          ),
          _SettingsTile(
            icon: Icons.notifications_outlined,
            title: '通知设置',
            subtitle: '推送通知、邮件通知偏好',
            onTap: () {
              // TODO: Navigate to notification settings
            },
          ),
          const SizedBox(height: 24),

          // App settings
          _SectionHeader(title: '应用设置'),
          _SettingsTile(
            icon: Icons.palette_outlined,
            title: '主题模式',
            subtitle: _getThemeModeText(themeMode),
            trailing: DropdownButton<ThemeMode>(
              value: themeMode,
              underline: const SizedBox(),
              items: const [
                DropdownMenuItem(value: ThemeMode.system, child: Text('跟随系统')),
                DropdownMenuItem(value: ThemeMode.light, child: Text('浅色模式')),
                DropdownMenuItem(value: ThemeMode.dark, child: Text('深色模式')),
              ],
              onChanged: (value) {
                if (value != null) {
                  ref.read(themeModeProvider.notifier).state = value;
                }
              },
            ),
          ),
          _SettingsTile(
            icon: Icons.language_outlined,
            title: '语言',
            subtitle: '简体中文',
            onTap: () {
              // TODO: Navigate to language settings
            },
          ),
          _SettingsTile(
            icon: Icons.attach_money_outlined,
            title: '默认货币',
            subtitle: 'CNY',
            onTap: () {
              // TODO: Navigate to currency settings
            },
          ),
          const SizedBox(height: 24),

          // Security & Privacy
          _SectionHeader(title: '安全与隐私'),
          _SettingsTile(
            icon: Icons.privacy_tip_outlined,
            title: '隐私政策',
            onTap: () => _launchUrl('https://ylpay.example.com/privacy'),
          ),
          _SettingsTile(
            icon: Icons.description_outlined,
            title: '用户协议',
            onTap: () => _launchUrl('https://ylpay.example.com/terms'),
          ),
          _SettingsTile(
            icon: Icons.help_outline,
            title: '帮助中心',
            onTap: () => _launchUrl('https://ylpay.example.com/help'),
          ),
          _SettingsTile(
            icon: Icons.bug_report_outlined,
            title: '问题反馈',
            onTap: () => _launchUrl('https://ylpay.example.com/feedback'),
          ),
          const SizedBox(height: 24),

          // About
          _SectionHeader(title: '关于'),
          _SettingsTile(
            icon: Icons.info_outline,
            title: '版本信息',
            subtitle: 'v1.0.0 (Build 1)',
            onTap: () => _showAboutDialog(context),
          ),
          _SettingsTile(
            icon: Icons.code_outlined,
            title: '开源协议',
            onTap: () => _launchUrl('https://github.com/ylpay/ylpay/blob/main/LICENSE'),
          ),
          const SizedBox(height: 24),

          // Logout button
          if (user != null) ...[
            CustomButton(
              text: '退出登录',
              isOutlined: true,
              leadingIcon: Icons.logout,
              foregroundColor: theme.colorScheme.error,
              onPressed: () => _showLogoutConfirmDialog(context, ref),
            ),
            const SizedBox(height: 16),
          ],
        ],
      ),
    );
  }

  String _getThemeModeText(ThemeMode mode) {
    switch (mode) {
      case ThemeMode.system:
        return '跟随系统';
      case ThemeMode.light:
        return '浅色模式';
      case ThemeMode.dark:
        return '深色模式';
    }
  }

  Future<void> _launchUrl(String url) async {
    final uri = Uri.parse(url);
    if (await canLaunchUrl(uri)) {
      await launchUrl(uri, mode: LaunchMode.externalApplication);
    }
  }

  void _showChangePasswordDialog(BuildContext context) {
    final formKey = GlobalKey<FormBuilderState>();
    bool isLoading = false;

    showDialog(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setState) => AlertDialog(
          title: const Text('修改密码'),
          content: FormBuilder(
            key: formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                FormBuilderTextField(
                  name: 'currentPassword',
                  decoration: const InputDecoration(labelText: '当前密码'),
                  obscureText: true,
                  validator: (v) => v?.isEmpty == true ? '请输入当前密码' : null,
                ),
                const SizedBox(height: 16),
                FormBuilderTextField(
                  name: 'newPassword',
                  decoration: const InputDecoration(labelText: '新密码'),
                  obscureText: true,
                  validator: (v) {
                    if (v?.isEmpty == true) return '请输入新密码';
                    if (v!.length < 8) return '密码至少8位';
                    return null;
                  },
                ),
                const SizedBox(height: 16),
                FormBuilderTextField(
                  name: 'confirmPassword',
                  decoration: const InputDecoration(labelText: '确认新密码'),
                  obscureText: true,
                  validator: (v) {
                    if (v != formKey.currentState?.fields['newPassword']?.value) {
                      return '两次输入不一致';
                    }
                    return null;
                  },
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('取消'),
            ),
            FilledButton(
              onPressed: isLoading
                  ? null
                  : () async {
                      if (!formKey.currentState!.saveAndValidate()) return;
                      setState(() => isLoading = true);
                      try {
                        // TODO: Call API
                        await Future.delayed(const Duration(seconds: 1));
                        if (context.mounted) {
                          Navigator.pop(context);
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('密码修改成功，请重新登录')),
                          );
                        }
                      } finally {
                        setState(() => isLoading = false);
                      }
                    },
              child: isLoading
                  ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                  : const Text('确认修改'),
            ),
          ],
        ),
      ),
    );
  }

  void _showLogoutConfirmDialog(BuildContext context, WidgetRef ref) {
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('确认退出登录'),
        content: const Text('您确定要退出登录吗？'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('取消'),
          ),
          FilledButton(
            onPressed: () async {
              Navigator.pop(context);
              await ref.read(authStateProvider.notifier).logout();
              if (context.mounted) {
                context.go('/login');
              }
            },
            child: const Text('退出'),
          ),
        ],
      ),
    );
  }

  void _showAboutDialog(BuildContext context) {
    showAboutDialog(
      context: context,
      applicationName: 'YLPay',
      applicationVersion: '1.0.0',
      applicationIcon: const Icon(Icons.account_balance_wallet, size: 48),
      children: [
        const Text('YLPay - 安全、便捷的加密货币支付平台'),
        const SizedBox(height: 16),
        const Text('© 2024 YLPay Team. All rights reserved.'),
      ],
    );
  }
}

class _SectionHeader extends StatelessWidget {
  final String title;

  const _SectionHeader({required this.title});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: 8, left: 4),
      child: Text(
        title,
        style: theme.textTheme.labelLarge?.copyWith(
          color: theme.colorScheme.primary,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
  }
}

class _SettingsTile extends StatelessWidget {
  final IconData icon;
  final String title;
  final String? subtitle;
  final Widget? trailing;
  final VoidCallback? onTap;

  const _SettingsTile({
    required this.icon,
    required this.title,
    this.subtitle,
    this.trailing,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: Container(
          padding: const EdgeInsets.all(8),
          decoration: BoxDecoration(
            color: theme.colorScheme.primaryContainer,
            borderRadius: BorderRadius.circular(8),
          ),
          child: Icon(icon, color: theme.colorScheme.onPrimaryContainer, size: 22),
        ),
        title: Text(title, style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w500)),
        subtitle: subtitle != null
            ? Text(subtitle!, style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurface.withValues(alpha: 0.6)))
            : null,
        trailing: trailing ?? (onTap != null ? Icon(Icons.chevron_right, color: theme.colorScheme.onSurface.withValues(alpha: 0.4)) : null),
        onTap: onTap,
      ),
    );
  }
}