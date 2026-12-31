import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_form_builder/flutter_form_builder.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/shared/widgets/custom_button.dart';
import 'package:ylpay/shared/widgets/empty_state.dart';

class WalletsPage extends ConsumerWidget {
  const WalletsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('数字钱包'),
        actions: [
          IconButton(
            icon: const Icon(Icons.add),
            onPressed: () => _showAddWalletDialog(context),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          // TODO: Refresh wallets
        },
        child: EmptyState(
          icon: Icons.account_balance_wallet_outlined,
          title: '暂无绑定钱包',
          subtitle: '绑定微信支付、支付宝或银联云闪付',
          actionText: '添加钱包',
          onAction: () => _showAddWalletDialog(context),
        ),
      ),
    );
  }

  void _showAddWalletDialog(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => const _AddWalletSheet(),
    );
  }
}

class _AddWalletSheet extends ConsumerStatefulWidget {
  const _AddWalletSheet();

  @override
  ConsumerState<_AddWalletSheet> createState() => _AddWalletSheetState();
}

class _AddWalletSheetState extends ConsumerState<_AddWalletSheet> {
  final _formKey = GlobalKey<FormBuilderState>();
  String _selectedProvider = 'wechat';
  bool _isLoading = false;

  static const _providers = [
    ('wechat', '微信支付', Icons.wechat),
    ('alipay', '支付宝', Icons.payment),
    ('unionpay', '银联云闪付', Icons.credit_card),
  ];

  Future<void> _submit() async {
    if (!_formKey.currentState!.saveAndValidate()) return;

    setState(() => _isLoading = true);

    try {
      // TODO: Call API to bind wallet
      await Future.delayed(const Duration(seconds: 1));
      if (mounted) {
        Navigator.pop(context);
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('钱包绑定成功')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('绑定失败: $e'), backgroundColor: Theme.of(context).colorScheme.error),
        );
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: EdgeInsets.only(
        bottom: MediaQuery.of(context).viewInsets.bottom,
        left: 16,
        right: 16,
        top: 16,
      ),
      child: FormBuilder(
        key: _formKey,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              '绑定数字钱包',
              style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w600),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 24),

            // Provider selection
            Text('选择钱包类型', style: theme.textTheme.titleMedium),
            const SizedBox(height: 12),
            Wrap(
              spacing: 12,
              runSpacing: 12,
              children: _providers.map((p) {
                final isSelected = _selectedProvider == p.$1;
                return ChoiceChip(
                  label: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(p.$3, size: 20, color: isSelected ? Colors.white : null),
                      const SizedBox(width: 8),
                      Text(p.$2),
                    ],
                  ),
                  selected: isSelected,
                  onSelected: (_) => setState(() => _selectedProvider = p.$1),
                  selectedColor: theme.colorScheme.primary,
                  labelStyle: TextStyle(
                    color: isSelected ? Colors.white : null,
                    fontWeight: isSelected ? FontWeight.w600 : FontWeight.w500,
                  ),
                );
              }).toList(),
            ),
            const SizedBox(height: 24),

            FormBuilderTextField(
              name: 'providerUserId',
              decoration: InputDecoration(
                labelText: '钱包用户ID',
                hintText: _selectedProvider == 'wechat'
                    ? '请输入微信 OpenID (以 o 开头)'
                    : _selectedProvider == 'alipay'
                        ? '请输入支付宝用户ID (16位数字)'
                        : '请输入银联账户ID',
                prefixIcon: const Icon(Icons.badge),
              ),
              validator: (value) {
                if (value == null || value.isEmpty) return '请输入用户ID';
                return null;
              },
            ),
            const SizedBox(height: 16),

            FormBuilderTextField(
              name: 'alias',
              decoration: const InputDecoration(
                labelText: '别名 (选填)',
                hintText: '例如: 我的微信支付',
                prefixIcon: Icon(Icons.label),
              ),
            ),
            const SizedBox(height: 24),

            PrimaryButton(
              text: '绑定钱包',
              isLoading: _isLoading,
              onPressed: _submit,
            ),
            const SizedBox(height: 16),
          ],
        ),
      ),
    );
  }
}