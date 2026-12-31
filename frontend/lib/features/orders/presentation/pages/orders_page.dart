import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/shared/widgets/empty_state.dart';

class OrdersPage extends ConsumerWidget {
  const OrdersPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('我的订单'),
          bottom: const TabBar(
            tabs: [
              Tab(text: '加密货币订单'),
              Tab(text: '法币交易'),
            ],
          ),
        ),
        body: const TabBarView(
          children: [
            _CryptoOrdersTab(),
            _FiatTransactionsTab(),
          ],
        ),
      ),
    );
  }
}

class _CryptoOrdersTab extends ConsumerWidget {
  const _CryptoOrdersTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return RefreshIndicator(
      onRefresh: () async {
        // TODO: Refresh orders
      },
      child: EmptyState(
        icon: Icons.receipt_long_outlined,
        title: '暂无加密货币订单',
        subtitle: '购买 USDT/USDC 后将显示在这里',
        actionText: '去购买',
        onAction: () => context.go('/crypto'),
      ),
    );
  }
}

class _FiatTransactionsTab extends ConsumerWidget {
  const _FiatTransactionsTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return RefreshIndicator(
      onRefresh: () async {
        // TODO: Refresh transactions
      },
      child: EmptyState(
        icon: Icons.attach_money,
        title: '暂无法币交易记录',
        subtitle: '充值、提现、转账记录将显示在这里',
      ),
    );
  }
}

/// Order detail page (for future use)
class OrderDetailPage extends ConsumerWidget {
  final int orderId;
  final bool isCrypto;

  const OrderDetailPage({
    super.key,
    required this.orderId,
    this.isCrypto = true,
  });

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(
        title: Text(isCrypto ? '加密货币订单详情' : '交易详情'),
      ),
      body: Center(
        child: Text(
          '订单详情页面 (ID: $orderId)',
          style: theme.textTheme.bodyLarge,
        ),
      ),
    );
  }
}