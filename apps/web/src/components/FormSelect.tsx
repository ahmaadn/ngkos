import { Description, Label, ListBox, Select } from "@heroui/react";

export interface SelectOption {
  id: string;
  label: string;
  description?: string;
}

interface FormSelectProps {
  label?: string;
  ariaLabel?: string;
  placeholder?: string;
  description?: string;
  value: string;
  onChange: (value: string) => void;
  options: readonly SelectOption[];
  isDisabled?: boolean;
  isRequired?: boolean;
  variant?: "primary" | "secondary";
  className?: string;
}

export function FormSelect({
  label,
  ariaLabel,
  placeholder = "Pilih...",
  description,
  value,
  onChange,
  options,
  isDisabled = false,
  isRequired = false,
  variant = "primary",
  className,
}: FormSelectProps) {
  return (
    <Select
      fullWidth
      variant={variant}
      placeholder={placeholder}
      aria-label={!label ? ariaLabel ?? placeholder : undefined}
      value={value || null}
      onChange={(key) => onChange(key !== null ? String(key) : "")}
      isDisabled={isDisabled}
      isRequired={isRequired}
      className={className}
    >
      {label && <Label>{label}</Label>}
      <Select.Trigger>
        <Select.Value />
        <Select.Indicator />
      </Select.Trigger>
      {description && <Description>{description}</Description>}
      <Select.Popover>
        <ListBox>
          {options.map((opt) => (
            <ListBox.Item key={opt.id} id={opt.id} textValue={opt.label}>
              <Label>{opt.label}</Label>
              {opt.description && <Description>{opt.description}</Description>}
              <ListBox.ItemIndicator />
            </ListBox.Item>
          ))}
        </ListBox>
      </Select.Popover>
    </Select>
  );
}
