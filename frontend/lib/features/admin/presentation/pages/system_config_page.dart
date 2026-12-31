import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:ylpay/shared/widgets/custom_button.dart';
import 'package:ylpay/shared/widgets/custom_text_field.dart';

class SystemConfigPage extends ConsumerWidget {
  const SystemConfigPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('系统配置'),
        actions: [
          IconButton(
            icon: const Icon(Icons.save),
            onPressed: () {
              // TODO: Save all configs
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(content: Text('配置已保存')),
              );
            },
          ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // General Settings
            _buildSection(
              context,
              title: '通用设置',
              icon: Icons.settings,
              children: [
                _buildConfigField(
                  context,
                  name: 'app_name',
                  label: '应用名称',
                  initialValue: 'YLPay',
                  hintText: '请输入应用名称',
                ),
                _buildConfigField(
                  context,
                  name: 'app_version',
                  label: '应用版本',
                  initialValue: '1.0.0',
                  hintText: '请输入版本号',
                ),
                _buildConfigField(
                  context,
                  name: 'support_email',
                  label: '客服邮箱',
                  initialValue: 'support@ylpay.com',
                  hintText: '请输入客服邮箱',
                  keyboardType: TextInputType.emailAddress,
                ),
                _buildConfigField(
                  context,
                  name: 'support_phone',
                  label: '客服电话',
                  initialValue: '400-123-4567',
                  hintText: '请输入客服电话',
                  keyboardType: TextInputType.phone,
                ),
                _buildSwitchField(
                  context,
                  name: 'maintenance_mode',
                  label: '维护模式',
                  value: false,
                  onChanged: (value) {
                    // TODO: Toggle maintenance mode
                  },
                ),
                _buildSwitchField(
                  context,
                  name: 'registration_enabled',
                  label: '开放注册',
                  value: true,
                  onChanged: (value) {
                    // TODO: Toggle registration
                  },
                ),
                _buildSwitchField(
                  context,
                  name: 'kyc_required',
                  label: '强制 KYC 认证',
                  value: true,
                  onChanged: (value) {
                    // TODO: Toggle KYC requirement
                  },
                ),
              ],
            ),
            const SizedBox(height: 24),

            // Trading Settings
            _buildSection(
              context,
              title: '交易设置',
              icon: Icons.trending_up,
              children: [
                _buildConfigField(
                  context,
                  name: 'min_order_amount',
                  label: '最小下单金额 (USDT)',
                  initialValue: '10',
                  hintText: '请输入最小金额',
                  keyboardType: TextInputType.number,
                ),
                _buildConfigField(
                  context,
                  name: 'max_order_amount',
                  label: '最大下单金额 (USDT)',
                  initialValue: '100000',
                  hintText: '请输入最大金额',
                  keyboardType: TextInputType.number,
                ),
                _buildConfigField(
                  context,
                  name: 'default_fee_rate',
                  label: '默认手续费率 (%)',
                  initialValue: '0.1',
                  hintText: '请输入手续费率',
                  keyboardType: TextInputType.number,
                ),
                _buildConfigField(
                  context,
                  name: 'price_precision',
                  label: '价格精度 (小数位)',
                  initialValue: '2',
                  hintText: '请输入价格精度',
                  keyboardType: TextInputType.number,
                ),
                _buildConfigField(
                  context,
                  name: 'amount_precision',
                  label: '数量精度 (小数位)',
                  initialValue: '4',
                  hintText: '请输入数量精度',
                  keyboardType: TextInputType.number,
                ),
                _buildSwitchField(
                  context,
                  name: 'auto_settlement',
                  label: '自动结算',
                  value: true,
                  onChanged: (value) {
                    // TODO: Toggle auto settlement
                  },
                ),
                _buildSwitchField(
                  context,
                  name: 'price_fluctuation_limit',
                  label: '价格波动限制',
                  value: false,
                  onChanged: (value) {
                    // TODO: Toggle price fluctuation limit
                  },
                ),
              ],
            ),
            const SizedBox(height: 24),

            // Exchange API Settings
            _buildSection(
              context,
              title: '交易所 API 配置',
              icon: Icons.account_balance,
              children: [
                Text(
                  'Binance (现货)',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: 12),
                _buildConfigField(
                  context,
                  name: 'binance_api_key',
                  label: 'API Key',
                  initialValue: '****************',
                  hintText: '请输入 Binance API Key',
                  obscureText: true,
                ),
                _buildConfigField(
                  context,
                  name: 'binance_api_secret',
                  label: 'API Secret',
                  initialValue: '****************',
                  hintText: '请输入 Binance API Secret',
                  obscureText: true,
                ),
                _buildSwitchField(
                  context,
                  name: 'binance_testnet',
                  label: '使用 Testnet',
                  value: false,
                  onChanged: (value) {
                    // TODO: Toggle testnet
                  },
                ),
                const SizedBox(height: 16),
                Text(
                  'Huobi/HTX (现货)',
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: 12),
                _buildConfigField(
                  context,
                  name: 'huobi_api_key',
                  label: 'API Key',
                  initialValue: '****************',
                  hintText: '请输入 Huobi API Key',
                  obscureText: true,
                ),
                _buildConfigField(
                  context,
                  name: 'huobi_api_secret',
                  label: 'API Secret',
                  initialValue: '****************',
                  hintText: '请输入 Huobi API Secret',
                  obscureText: true,
                ),
                _buildSwitchField(
                  context,
                  name: 'huobi_testnet',
                  label: '使用 Testnet',
                  value: false,
                  onChanged: (value) {
                    // TODO: Toggle testnet
                  },
                ),
              ],
            ),
            const SizedBox(height: 24),

            // Payment Gateway Settings
            _buildSection(
              context,
              title: '支付网关配置',
              icon: Icons.payment,
              children: [
                _buildPaymentGateway(
                  context,
                  name: 'wechat',
                  title: '微信支付',
                  icon: Icons.wechat,
                  color: Colors.green,
                  enabled: true,
                ),
                _buildPaymentGateway(
                  context,
                  name: 'alipay',
                  title: '支付宝',
                  icon: Icons.account_balance_wallet,
                  color: Colors.blue,
                  enabled: true,
                ),
                _buildPaymentGateway(
                  context,
                  name: 'unionpay',
                  title: '银联支付',
                  icon: Icons.credit_card,
                  color: Colors.red,
                  enabled: false,
                ),
              ],
            ),
            const SizedBox(height: 24),

            // Security Settings
            _buildSection(
              context,
              title: '安全设置',
              icon: Icons.security,
              children: [
                _buildConfigField(
                  context,
                  name: 'jwt_secret',
                  label: 'JWT 密钥',
                  initialValue: '****************',
                  hintText: '请输入 JWT 密钥',
                  obscureText: true,
                ),
                _buildConfigField(
                  context,
                  name: 'jwt_expire_hours',
                  label: 'Token 过期时间 (小时)',
                  initialValue: '24',
                  hintText: '请输入过期小时数',
                  keyboardType: TextInputType.number,
                ),
                _buildConfigField(
                  context,
                  name: 'aes_key',
                  label: 'AES 加密密钥',
                  initialValue: '****************',
                  hintText: '请输入 32 字节 AES 密钥',
                  obscureText: true,
                ),
                _buildConfigField(
                  context,
                  name: 'rate_limit_requests',
                  label: 'API 限流 (次/分钟)',
                  initialValue: '100',
                  hintText: '请输入限流次数',
                  keyboardType: TextInputType.number,
                ),
                _buildSwitchField(
                  context,
                  name: 'two_factor_required',
                  label: '管理员强制 2FA',
                  value: true,
                  onChanged: (value) {
                    // TODO: Toggle 2FA requirement
                  },
                ),
                _buildSwitchField(
                  context,
                  name: 'ip_whitelist_enabled',
                  label: 'IP 白名单',
                  value: false,
                  onChanged: (value) {
                    // TODO: Toggle IP whitelist
                  },
                ),
              ],
            ),
            const SizedBox(height: 24),

            // Notification Settings
            _buildSection(
              context,
              title: '通知设置',
              icon: Icons.notifications,
              children: [
                _buildSwitchField(
                  context,
                  name: 'email_notifications',
                  label: '邮件通知',
                  value: true,
                  onChanged: (value) {
                    // TODO: Toggle email notifications
                  },
                ),
                _buildConfigField(
                  context,
                  name: 'smtp_host',
                  label: 'SMTP 服务器',
                  initialValue: 'smtp.example.com',
                  hintText: '请输入 SMTP 主机',
                ),
                _buildConfigField(
                  context,
                  name: 'smtp_port',
                  label: 'SMTP 端口',
                  initialValue: '587',
                  hintText: '请输入端口',
                  keyboardType: TextInputType.number,
                ),
                _buildConfigField(
                  context,
                  name: 'smtp_user',
                  label: 'SMTP 用户名',
                  initialValue: 'noreply@example.com',
                  hintText: '请输入用户名',
                ),
                _buildConfigField(
                  context,
                  name: 'smtp_password',
                  label: 'SMTP 密码',
                  initialValue: '****************',
                  hintText: '请输入密码',
                  obscureText: true,
                ),
                const SizedBox(height: 16),
                _buildSwitchField(
                  context,
                  name: 'push_notifications',
                  label: '推送通知',
                  value: true,
                  onChanged: (value) {
                    // TODO: Toggle push notifications
                  },
                ),
                _buildConfigField(
                  context,
                  name: 'firebase_server_key',
                  label: 'Firebase Server Key',
                  initialValue: '****************',
                  hintText: '请输入 Firebase Server Key',
                  obscureText: true,
                ),
              ],
            ),
            const SizedBox(height: 32),

            // Save Button
            Row(
              children: [
                Expanded(
                  child: SecondaryButton(
                    text: '重置为默认',
                    leadingIcon: Icons.restore,
                    onPressed: () {
                      // TODO: Reset to defaults
                    },
                  ),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: CustomButton(
                    text: '保存所有配置',
                    leadingIcon: Icons.save,
                    onPressed: () {
                      ScaffoldMessenger.of(context).showSnackBar(
                        const SnackBar(content: Text('配置已保存')),
                      );
                    },
                  ),
                ),
              ],
            ),
            const SizedBox(height: 24),
          ],
        ),
      ),
    );
  }

  Widget _buildSection(
    BuildContext context, {
    required String title,
    required IconData icon,
    required List<Widget> children,
  }) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: Theme.of(context).colorScheme.primaryContainer,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Icon(
                    icon,
                    color: Theme.of(context).colorScheme.onPrimaryContainer,
                    size: 20,
                  ),
                ),
                const SizedBox(width: 12),
                Text(
                  title,
                  style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w600),
                ),
              ],
            ),
            const SizedBox(height: 20),
            ...children,
          ],
        ),
      ),
    );
  }

  Widget _buildConfigField(
    BuildContext context, {
    required String name,
    required String label,
    required String initialValue,
    required String hintText,
    TextInputType keyboardType = TextInputType.text,
    bool obscureText = false,
  }) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: CustomTextField(
        name: name,
        label: label,
        initialValue: initialValue,
        hintText: hintText,
        keyboardType: keyboardType,
        obscureText: obscureText,
        onChanged: (value) {
          // TODO: Save field value
        },
      ),
    );
  }

  Widget _buildSwitchField(
    BuildContext context, {
    required String name,
    required String label,
    required bool value,
    required ValueChanged<bool> onChanged,
  }) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: Row(
        children: [
          Expanded(
            child: Text(
              label,
              style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w500),
            ),
          ),
          Switch(
            value: value,
            onChanged: onChanged,
          ),
        ],
      ),
    );
  }

  Widget _buildPaymentGateway(
    BuildContext context, {
    required String name,
    required String title,
    required IconData icon,
    required Color color,
    required bool enabled,
  }) {
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: ExpansionTile(
        leading: Container(
          padding: const EdgeInsets.all(8),
          decoration: BoxDecoration(
            color: enabled ? color.withValues(alpha: 0.15) : Colors.grey.withValues(alpha: 0.15),
            borderRadius: BorderRadius.circular(8),
          ),
          child: Icon(icon, color: enabled ? color : Colors.grey, size: 24),
        ),
        title: Text(
          title,
          style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
        ),
        trailing: Switch(
          value: enabled,
          onChanged: (value) {
            // TODO: Toggle gateway
          },
        ),
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
            child: Column(
              children: [
                _buildConfigField(
                  context,
                  name: '${name}_app_id',
                  label: 'App ID / 商户号',
                  initialValue: '****************',
                  hintText: '请输入 App ID',
                ),
                _buildConfigField(
                  context,
                  name: '${name}_api_key',
                  label: 'API Key / 公钥',
                  initialValue: '****************',
                  hintText: '请输入 API Key',
                  obscureText: true,
                ),
                _buildConfigField(
                  context,
                  name: '${name}_api_secret',
                  label: 'API Secret / 私钥',
                  initialValue: '****************',
                  hintText: '请输入 API Secret',
                  obscureText: true,
                ),
                _buildConfigField(
                  context,
                  name: '${name}_notify_url',
                  label: '异步通知地址',
                  initialValue: 'https://api.ylpay.com/callbacks/$name',
                  hintText: '请输入回调地址',
                ),
                _buildConfigField(
                  context,
                  name: '${name}_return_url',
                  label: '同步跳转地址',
                  initialValue: 'https://app.ylpay.com/pay/return',
                  hintText: '请输入跳转地址',
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}