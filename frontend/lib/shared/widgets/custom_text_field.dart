import 'package:flutter_form_builder/flutter_form_builder.dart';
import 'package:material_ui/material_ui.dart';

class CustomTextField extends StatelessWidget {
  final String name;
  final String label;
  final String? hintText;
  final String? initialValue;
  final IconData? prefixIcon;
  final IconData? suffixIcon;
  final VoidCallback? onSuffixIconPressed;
  final bool obscureText;
  final TextInputType? keyboardType;
  final TextInputAction? textInputAction;
  final String? Function(String?)? validator;
  final void Function(String?)? onChanged;
  final void Function(String?)? onSubmitted;
  final bool enabled;
  final int? maxLines;
  final int? maxLength;
  final TextCapitalization textCapitalization;
  final AutovalidateMode autovalidateMode;

  const CustomTextField({
    super.key,
    required this.name,
    required this.label,
    this.hintText,
    this.initialValue,
    this.prefixIcon,
    this.suffixIcon,
    this.onSuffixIconPressed,
    this.obscureText = false,
    this.keyboardType,
    this.textInputAction,
    this.validator,
    this.onChanged,
    this.onSubmitted,
    this.enabled = true,
    this.maxLines = 1,
    this.maxLength,
    this.textCapitalization = TextCapitalization.none,
    this.autovalidateMode = AutovalidateMode.onUserInteraction,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return FormBuilderTextField(
      name: name,
      initialValue: initialValue,
      decoration: InputDecoration(
        labelText: label,
        hintText: hintText,
        prefixIcon: prefixIcon != null
            ? Icon(prefixIcon, color: theme.colorScheme.onSurface.withValues(alpha: 0.5))
            : null,
        suffixIcon: suffixIcon != null
            ? IconButton(
                icon: Icon(suffixIcon, color: theme.colorScheme.onSurface.withValues(alpha: 0.5)),
                onPressed: onSuffixIconPressed,
              )
            : null,
        counterText: maxLength != null ? '' : null,
      ),
      obscureText: obscureText,
      keyboardType: keyboardType,
      textInputAction: textInputAction,
      validator: validator,
      onChanged: onChanged,
      onSubmitted: onSubmitted,
      enabled: enabled,
      maxLines: maxLines,
      maxLength: maxLength,
      textCapitalization: textCapitalization,
      autovalidateMode: autovalidateMode,
      style: theme.textTheme.bodyLarge,
    );
  }
}

/// Search text field variant
class SearchTextField extends StatelessWidget {
  final String name;
  final String hintText;
  final ValueChanged<String>? onChanged;
  final VoidCallback? onClear;
  final String? initialValue;

  const SearchTextField({
    super.key,
    required this.name,
    this.hintText = '搜索...',
    this.onChanged,
    this.onClear,
    this.initialValue,
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final controller = TextEditingController(text: initialValue);

    return FormBuilderTextField(
      name: name,
      controller: controller,
      decoration: InputDecoration(
        hintText: hintText,
        prefixIcon: Icon(Icons.search, color: theme.colorScheme.onSurface.withValues(alpha: 0.5)),
        suffixIcon: controller.text.isNotEmpty
            ? IconButton(
                icon: Icon(Icons.clear, color: theme.colorScheme.onSurface.withValues(alpha: 0.5)),
                onPressed: () {
                  controller.clear();
                  onClear?.call();
                  onChanged?.call('');
                },
              )
            : null,
        filled: true,
        fillColor: theme.colorScheme.surfaceContainerHighest.withValues(alpha: 0.5),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12),
          borderSide: BorderSide.none,
        ),
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      ),
      onChanged: (value) {
        onChanged?.call(value ?? '');
      },
      style: theme.textTheme.bodyLarge,
    );
  }
}

/// Number input field
class NumberInputField extends StatelessWidget {
  final String name;
  final String label;
  final String? hintText;
  final double? min;
  final double? max;
  final int? decimalPlaces;
  final String? prefixText;
  final String? suffixText;
  final FormFieldValidator<double>? validator;
  final ValueChanged<double>? onChanged;

  const NumberInputField({
    super.key,
    required this.name,
    required this.label,
    this.hintText,
    this.min,
    this.max,
    this.decimalPlaces,
    this.prefixText,
    this.suffixText,
    this.validator,
    this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return FormBuilderTextField(
      name: name,
      decoration: InputDecoration(
        labelText: label,
        hintText: hintText,
        prefixText: prefixText,
        suffixText: suffixText,
        prefixIcon: const Icon(Icons.numbers),
      ),
      keyboardType: TextInputType.numberWithOptions(decimal: decimalPlaces != null && decimalPlaces! > 0),
      validator: (value) {
        if (value == null || value.isEmpty) return '请输入数值';
        final num = double.tryParse(value);
        if (num == null) return '请输入有效数字';
        if (min != null && num < min!) return '不能小于 $min';
        if (max != null && num > max!) return '不能大于 $max';
        return validator?.call(num);
      },
      onChanged: (value) {
        if (value != null && value.isNotEmpty) {
          final num = double.tryParse(value);
          if (num != null) onChanged?.call(num);
        }
      },
    );
  }
}