import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_form_builder/flutter_form_builder.dart';
import 'package:form_builder_validators/form_builder_validators.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/core/auth/auth_provider.dart';
import 'package:ylpay/shared/widgets/custom_button.dart';
import 'package:ylpay/shared/widgets/custom_text_field.dart';

class RegisterPage extends ConsumerStatefulWidget {
  const RegisterPage({super.key});

  @override
  ConsumerState<RegisterPage> createState() => _RegisterPageState();
}

class _RegisterPageState extends ConsumerState<RegisterPage> {
  final _formKey = GlobalKey<FormBuilderState>();
  bool _obscurePassword = true;
  bool _obscureConfirmPassword = true;
  bool _isLoading = false;

  Future<void> _handleRegister() async {
    if (!_formKey.currentState!.saveAndValidate()) return;

    final formData = _formKey.currentState!.value;
    final username = formData['username'] as String;
    final email = formData['email'] as String;
    final password = formData['password'] as String;

    setState(() => _isLoading = true);

    try {
      await ref.read(authStateProvider.notifier).register(
            username: username,
            email: email,
            password: password,
          );
      if (mounted) {
        context.go('/home');
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('注册失败: ${e.toString()}'),
            backgroundColor: Theme.of(context).colorScheme.error,
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 400),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  // Logo
                  Icon(
                    Icons.account_balance_wallet,
                    size: 80,
                    color: theme.colorScheme.primary,
                  ),
                  const SizedBox(height: 24),

                  // Title
                  Text(
                    '创建账户',
                    style: theme.textTheme.headlineMedium?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 8),
                  Text(
                    '注册您的 YLPay 账户',
                    style: theme.textTheme.bodyLarge?.copyWith(
                      color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
                    ),
                    textAlign: TextAlign.center,
                  ),
                  const SizedBox(height: 32),

                  // Form
                  FormBuilder(
                    key: _formKey,
                    child: Column(
                      children: [
                        CustomTextField(
                          name: 'username',
                          label: '用户名',
                          hintText: '请输入用户名 (3-20位字母数字下划线)',
                          prefixIcon: Icons.person_outline,
                          validator: FormBuilderValidators.compose([
                            FormBuilderValidators.required(errorText: '请输入用户名'),
                            FormBuilderValidators.minLength(3, errorText: '用户名至少3位'),
                            FormBuilderValidators.maxLength(20, errorText: '用户名最多20位'),
                            FormBuilderValidators.match(
                              RegExp(r'^[a-zA-Z0-9_]+$'),
                              errorText: '仅支持字母、数字、下划线',
                            ),
                          ]),
                        ),
                        const SizedBox(height: 16),

                        CustomTextField(
                          name: 'email',
                          label: '邮箱',
                          hintText: '请输入邮箱地址',
                          prefixIcon: Icons.email_outlined,
                          keyboardType: TextInputType.emailAddress,
                          validator: FormBuilderValidators.compose([
                            FormBuilderValidators.required(errorText: '请输入邮箱'),
                            FormBuilderValidators.email(errorText: '邮箱格式不正确'),
                          ]),
                        ),
                        const SizedBox(height: 16),

                        CustomTextField(
                          name: 'password',
                          label: '密码',
                          hintText: '请输入密码 (至少8位)',
                          prefixIcon: Icons.lock_outline,
                          obscureText: _obscurePassword,
                          suffixIcon: _obscurePassword ? Icons.visibility_off : Icons.visibility,
                          onSuffixIconPressed: () => setState(() => _obscurePassword = !_obscurePassword),
                          validator: FormBuilderValidators.compose([
                            FormBuilderValidators.required(errorText: '请输入密码'),
                            FormBuilderValidators.minLength(8, errorText: '密码至少8位'),
                          ]),
                        ),
                        const SizedBox(height: 16),

                        CustomTextField(
                          name: 'confirmPassword',
                          label: '确认密码',
                          hintText: '请再次输入密码',
                          prefixIcon: Icons.lock_outline,
                          obscureText: _obscureConfirmPassword,
                          suffixIcon: _obscureConfirmPassword ? Icons.visibility_off : Icons.visibility,
                          onSuffixIconPressed: () => setState(() => _obscureConfirmPassword = !_obscureConfirmPassword),
                          validator: FormBuilderValidators.compose([
                            FormBuilderValidators.required(errorText: '请确认密码'),
                            (value) {
                              final password = _formKey.currentState?.fields['password']?.value;
                              if (value != password) {
                                return '两次输入的密码不一致';
                              }
                              return null;
                            },
                          ]),
                        ),
                        const SizedBox(height: 24),

                        // Register button
                        CustomButton(
                          text: '注册',
                          isLoading: _isLoading,
                          onPressed: _handleRegister,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 24),

                  // Login link
                  Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Text(
                        '已有账户? ',
                        style: theme.textTheme.bodyMedium?.copyWith(
                          color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
                        ),
                      ),
                      TextButton(
                        onPressed: () => context.go('/login'),
                        child: const Text('去登录'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}