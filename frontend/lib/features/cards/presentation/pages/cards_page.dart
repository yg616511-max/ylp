import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_form_builder/flutter_form_builder.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/shared/widgets/custom_button.dart';
import 'package:ylpay/shared/widgets/empty_state.dart';

class CardsPage extends ConsumerWidget {
  const CardsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('我的银行卡'),
        actions: [
          IconButton(
            icon: const Icon(Icons.add),
            onPressed: () => _showAddCardDialog(context),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          // TODO: Refresh cards
        },
        child: EmptyState(
          icon: Icons.credit_card_outlined,
          title: '暂无绑定银行卡',
          subtitle: '添加银行卡以便快速支付',
          actionText: '添加银行卡',
          onAction: () => _showAddCardDialog(context),
        ),
      ),
    );
  }

  void _showAddCardDialog(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => const _AddCardSheet(),
    );
  }
}

class _AddCardSheet extends ConsumerStatefulWidget {
  const _AddCardSheet();

  @override
  ConsumerState<_AddCardSheet> createState() => _AddCardSheetState();
}

class _AddCardSheetState extends ConsumerState<_AddCardSheet> {
  final _formKey = GlobalKey<FormBuilderState>();
  bool _isLoading = false;

  Future<void> _submit() async {
    if (!_formKey.currentState!.saveAndValidate()) return;

    setState(() => _isLoading = true);

    try {
      // TODO: Call API to bind card
      await Future.delayed(const Duration(seconds: 1));
      if (mounted) {
        Navigator.pop(context);
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('银行卡绑定成功')),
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
              '添加银行卡',
              style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w600),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 24),

            FormBuilderTextField(
              name: 'cardNumber',
              decoration: const InputDecoration(
                labelText: '卡号',
                hintText: '请输入16-19位卡号',
                prefixIcon: Icon(Icons.credit_card),
              ),
              keyboardType: TextInputType.number,
              validator: (value) {
                if (value == null || value.isEmpty) return '请输入卡号';
                final digits = value.replaceAll(RegExp(r'\s'), '');
                if (digits.length < 16 || digits.length > 19) return '卡号长度不正确';
                return null;
              },
            ),
            const SizedBox(height: 16),

            Row(
              children: [
                Expanded(
                  child: FormBuilderTextField(
                    name: 'expiryMonth',
                    decoration: const InputDecoration(
                      labelText: '月',
                      hintText: 'MM',
                    ),
                    keyboardType: TextInputType.number,
                    validator: (value) {
                      if (value == null || value.isEmpty) return '必填';
                      final m = int.tryParse(value);
                      if (m == null || m < 1 || m > 12) return '无效';
                      return null;
                    },
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: FormBuilderTextField(
                    name: 'expiryYear',
                    decoration: const InputDecoration(
                      labelText: '年',
                      hintText: 'YYYY',
                    ),
                    keyboardType: TextInputType.number,
                    validator: (value) {
                      if (value == null || value.isEmpty) return '必填';
                      final y = int.tryParse(value);
                      if (y == null || y < 2024 || y > 2050) return '无效';
                      return null;
                    },
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),

            FormBuilderDropdown<String>(
              name: 'cardType',
              decoration: const InputDecoration(
                labelText: '卡类型',
                prefixIcon: Icon(Icons.category),
              ),
              items: const [
                DropdownMenuItem(value: 'debit', child: Text('储蓄卡')),
                DropdownMenuItem(value: 'credit', child: Text('信用卡')),
                DropdownMenuItem(value: 'prepaid', child: Text('预付卡')),
              ],
              validator: (value) => value == null ? '请选择卡类型' : null,
            ),
            const SizedBox(height: 16),

            FormBuilderTextField(
              name: 'cardholderName',
              decoration: const InputDecoration(
                labelText: '持卡人姓名 (选填)',
                prefixIcon: Icon(Icons.person),
              ),
            ),
            const SizedBox(height: 16),

            FormBuilderTextField(
              name: 'issuingBank',
              decoration: const InputDecoration(
                labelText: '发卡行 (选填)',
                prefixIcon: Icon(Icons.account_balance),
              ),
            ),
            const SizedBox(height: 24),

            PrimaryButton(
              text: '绑定银行卡',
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