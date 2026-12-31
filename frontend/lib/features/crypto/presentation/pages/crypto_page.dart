import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_form_builder/flutter_form_builder.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/shared/widgets/custom_button.dart';
import 'package:ylpay/shared/widgets/empty_state.dart';

class CryptoPage extends ConsumerWidget {
  const CryptoPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('加密货币'),
        actions: [
          IconButton(
            icon: const Icon(Icons.qr_code),
            onPressed: () {
              // TODO: Show deposit QR code
            },
          ),
          IconButton(
            icon: const Icon(Icons.swap_horiz),
            onPressed: () {
              // TODO: Navigate to swap
            },
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          // TODO: Refresh balances and orders
        },
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Balance cards
              _BalanceCard(
                title: 'USDT 余额',
                amount: '0.0000',
                icon: Icons.currency_bitcoin,
                color: theme.colorScheme.primary,
                onTap: () => _showDepositDialog(context),
              ),
              const SizedBox(height: 12),
              _BalanceCard(
                title: 'USDC 余额',
                amount: '0.0000',
                icon: Icons.monetization_on,
                color: theme.colorScheme.secondary,
                onTap: () => _showDepositDialog(context),
              ),
              const SizedBox(height: 24),

              // Quick actions
              Text(
                '快捷操作',
                style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: PrimaryButton(
                      text: '买入 USDT',
                      leadingIcon: Icons.add,
                      onPressed: () => _showBuyDialog(context),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: SecondaryButton(
                      text: '充值',
                      leadingIcon: Icons.qr_code,
                      onPressed: () => _showDepositDialog(context),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      icon: const Icon(Icons.send),
                      label: const Text('提现'),
                      onPressed: () => _showWithdrawDialog(context),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: OutlinedButton.icon(
                      icon: const Icon(Icons.swap_horiz),
                      label: const Text('兑换'),
                      onPressed: () {
                        // TODO: Navigate to swap
                      },
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 24),

              // Market info (placeholder)
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '行情概览',
                        style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
                      ),
                      const SizedBox(height: 12),
                      _MarketRow(
                        symbol: 'USDT/USDC',
                        price: '1.0000',
                        change: '+0.02%',
                        isPositive: true,
                      ),
                      const Divider(),
                      _MarketRow(
                        symbol: 'BTC/USDT',
                        price: '43,250.00',
                        change: '-1.23%',
                        isPositive: false,
                      ),
                      const Divider(),
                      _MarketRow(
                        symbol: 'ETH/USDT',
                        price: '2,340.50',
                        change: '+0.56%',
                        isPositive: true,
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 24),

              // Recent orders
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    '最近订单',
                    style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600),
                  ),
                  TextButton(
                    onPressed: () => context.go('/orders'),
                    child: const Text('查看全部'),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              EmptyState(
                icon: Icons.receipt_long_outlined,
                title: '暂无加密货币订单',
                subtitle: '购买 USDT/USDC 后将显示在这里',
                actionText: '立即购买',
                onAction: () => _showBuyDialog(context),
              ),
            ],
          ),
        ),
      ),
    );
  }

  void _showBuyDialog(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => const _BuyCryptoSheet(),
    );
  }

  void _showDepositDialog(BuildContext context) {
    showDialog(
      context: context,
      builder: (context) => const _DepositDialog(),
    );
  }

  void _showWithdrawDialog(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (context) => const _WithdrawSheet(),
    );
  }
}

class _BuyCryptoSheet extends ConsumerStatefulWidget {
  const _BuyCryptoSheet();

  @override
  ConsumerState<_BuyCryptoSheet> createState() => _BuyCryptoSheetState();
}

class _BuyCryptoSheetState extends ConsumerState<_BuyCryptoSheet> {
  final _formKey = GlobalKey<FormBuilderState>();
  String _selectedCoin = 'USDT';
  String _paymentMethod = 'card';
  bool _isLoading = false;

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
              '购买加密货币',
              style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w600),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 24),

            // Coin selection
            Text('选择币种', style: theme.textTheme.titleMedium),
            const SizedBox(height: 12),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'USDT', label: Text('USDT'), icon: Icon(Icons.currency_bitcoin)),
                ButtonSegment(value: 'USDC', label: Text('USDC'), icon: Icon(Icons.monetization_on)),
              ],
              selected: {_selectedCoin},
              onSelectionChanged: (set) => setState(() => _selectedCoin = set.first),
            ),
            const SizedBox(height: 24),

            // Amount
            FormBuilderTextField(
              name: 'amount',
              decoration: const InputDecoration(
                labelText: '购买金额 (USDT)',
                hintText: '例如: 100',
                prefixIcon: Icon(Icons.attach_money),
              ),
              keyboardType: TextInputType.numberWithOptions(decimal: true),
              validator: (value) {
                if (value == null || value.isEmpty) return '请输入金额';
                final amount = double.tryParse(value);
                if (amount == null || amount <= 0) return '请输入有效金额';
                if (amount < 10) return '最少购买 10 USDT';
                return null;
              },
            ),
            const SizedBox(height: 24),

            // Payment method
            Text('支付方式', style: theme.textTheme.titleMedium),
            const SizedBox(height: 12),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(
                  value: 'card',
                  label: Text('银行卡'),
                  icon: Icon(Icons.credit_card),
                ),
                ButtonSegment(
                  value: 'wallet',
                  label: Text('钱包'),
                  icon: Icon(Icons.account_balance_wallet),
                ),
              ],
              selected: {_paymentMethod},
              onSelectionChanged: (set) => setState(() => _paymentMethod = set.first),
            ),
            const SizedBox(height: 24),

            PrimaryButton(
              text: '确认购买',
              isLoading: _isLoading,
              onPressed: () async {
                if (!_formKey.currentState!.saveAndValidate()) return;

                setState(() => _isLoading = true);
                try {
                  // TODO: Call API
                  await Future.delayed(const Duration(seconds: 1));
                  if (mounted) {
                    Navigator.pop(context);
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('订单创建成功，正在处理中...')),
                    );
                    context.go('/orders');
                  }
                } catch (e) {
                  if (mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(content: Text('购买失败: $e'), backgroundColor: theme.colorScheme.error),
                    );
                  }
                } finally {
                  if (mounted) setState(() => _isLoading = false);
                }
              },
            ),
            const SizedBox(height: 16),
          ],
        ),
      ),
    );
  }
}

class _DepositDialog extends StatelessWidget {
  const _DepositDialog();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return AlertDialog(
      title: const Text('充值地址'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('网络: ERC20 (Ethereum)', style: theme.textTheme.titleMedium),
          const SizedBox(height: 12),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: theme.colorScheme.surfaceContainerHighest,
              borderRadius: BorderRadius.circular(8),
            ),
            child: Row(
              children: [
                Expanded(
                  child: SelectableText(
                    '0x0000000000000000000000000000000000000000',
                    style: theme.textTheme.bodyMedium?.copyWith(fontFamily: 'monospace'),
                  ),
                ),
                IconButton(
                  icon: const Icon(Icons.copy),
                  onPressed: () {
                    // TODO: Copy to clipboard
                  },
                ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Text(
            '⚠️ 仅支持 ERC20 网络充值，其他网络资产将无法找回',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.error),
          ),
        ],
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('关闭'),
        ),
      ],
    );
  }
}

class _WithdrawSheet extends ConsumerStatefulWidget {
  const _WithdrawSheet();

  @override
  ConsumerState<_WithdrawSheet> createState() => _WithdrawSheetState();
}

class _WithdrawSheetState extends ConsumerState<_WithdrawSheet> {
  final _formKey = GlobalKey<FormBuilderState>();
  String _selectedCoin = 'USDT';
  String _selectedNetwork = 'ERC20';
  bool _isLoading = false;

  static const _networks = {
    'USDT': ['ERC20', 'TRC20', 'BEP20'],
    'USDC': ['ERC20', 'TRC20', 'BEP20'],
  };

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
              '提现',
              style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w600),
              textAlign: TextAlign.center,
            ),
            const SizedBox(height: 24),

            // Coin selection
            Text('币种', style: theme.textTheme.titleMedium),
            const SizedBox(height: 12),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'USDT', label: Text('USDT')),
                ButtonSegment(value: 'USDC', label: Text('USDC')),
              ],
              selected: {_selectedCoin},
              onSelectionChanged: (set) => setState(() => _selectedCoin = set.first),
            ),
            const SizedBox(height: 16),

            // Network selection
            Text('网络', style: theme.textTheme.titleMedium),
            const SizedBox(height: 12),
            FormBuilderDropdown<String>(
              name: 'network',
              initialValue: _selectedNetwork,
              decoration: const InputDecoration(
                labelText: '选择网络',
                prefixIcon: Icon(Icons.network_check),
              ),
              items: _networks[_selectedCoin]!
                  .map((n) => DropdownMenuItem(value: n, child: Text(n)))
                  .toList(),
              onChanged: (v) => setState(() => _selectedNetwork = v!),
            ),
            const SizedBox(height: 16),

            // Address
            FormBuilderTextField(
              name: 'address',
              decoration: const InputDecoration(
                labelText: '提现地址',
                hintText: '请输入目标钱包地址',
                prefixIcon: Icon(Icons.link),
              ),
              validator: (value) {
                if (value == null || value.isEmpty) return '请输入地址';
                return null;
              },
            ),
            const SizedBox(height: 16),

            // Amount
            FormBuilderTextField(
              name: 'amount',
              decoration: const InputDecoration(
                labelText: '提现数量',
                hintText: '例如: 100',
                prefixIcon: Icon(Icons.attach_money),
              ),
              keyboardType: TextInputType.numberWithOptions(decimal: true),
              validator: (value) {
                if (value == null || value.isEmpty) return '请输入数量';
                final amount = double.tryParse(value);
                if (amount == null || amount <= 0) return '请输入有效数量';
                if (amount < 10) return '最少提现 10 USDT';
                return null;
              },
            ),
            const SizedBox(height: 16),

            // Fee info
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: theme.colorScheme.primaryContainer.withValues(alpha: 0.3),
                borderRadius: BorderRadius.circular(8),
              ),
              child: Row(
                children: [
                  Icon(Icons.info_outline, color: theme.colorScheme.primary, size: 20),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      '预计手续费: 根据网络拥堵情况动态计算，提交时确认',
                      style: theme.textTheme.bodySmall,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 24),

            PrimaryButton(
              text: '提交提现',
              isLoading: _isLoading,
              onPressed: () async {
                if (!_formKey.currentState!.saveAndValidate()) return;

                setState(() => _isLoading = true);
                try {
                  // TODO: Call API
                  await Future.delayed(const Duration(seconds: 1));
                  if (mounted) {
                    Navigator.pop(context);
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('提现申请已提交，请等待处理')),
                    );
                    context.go('/orders');
                  }
                } catch (e) {
                  if (mounted) {
                    ScaffoldMessenger.of(context).showSnackBar(
                      SnackBar(content: Text('提现失败: $e'), backgroundColor: theme.colorScheme.error),
                    );
                  }
                } finally {
                  if (mounted) setState(() => _isLoading = false);
                }
              },
            ),
            const SizedBox(height: 16),
          ],
        ),
      ),
    );
  }
}

class _BalanceCard extends StatelessWidget {
  final String title;
  final String amount;
  final IconData icon;
  final Color color;
  final VoidCallback? onTap;

  const _BalanceCard({
    required this.title,
    required this.amount,
    required this.icon,
    required this.color,
    this.onTap,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(16),
      child: Container(
        padding: const EdgeInsets.all(20),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(16),
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              color.withValues(alpha: 0.15),
              color.withValues(alpha: 0.05),
            ],
          ),
          border: Border.all(color: color.withValues(alpha: 0.2)),
        ),
        child: Row(
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: color.withValues(alpha: 0.2),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(icon, color: color, size: 28),
            ),
            const SizedBox(width: 16),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    amount,
                    style: theme.textTheme.headlineSmall?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    title,
                    style: theme.textTheme.bodyMedium?.copyWith(
                      color: theme.colorScheme.onSurface.withValues(alpha: 0.6),
                    ),
                  ),
                ],
              ),
            ),
            Icon(
              Icons.chevron_right,
              color: theme.colorScheme.onSurface.withValues(alpha: 0.4),
            ),
          ],
        ),
      ),
    );
  }
}

class _MarketRow extends StatelessWidget {
  final String symbol;
  final String price;
  final String change;
  final bool isPositive;

  const _MarketRow({
    required this.symbol,
    required this.price,
    required this.change,
    required this.isPositive,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final color = isPositive ? Colors.green : Colors.red;

    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(symbol, style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600)),
        Column(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Text(price, style: theme.textTheme.bodyLarge?.copyWith(fontWeight: FontWeight.w600)),
            Text(
              change,
              style: theme.textTheme.bodySmall?.copyWith(
                color: color,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
      ],
    );
  }
}