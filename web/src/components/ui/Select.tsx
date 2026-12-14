import {
  Combobox,
  ComboboxButton,
  ComboboxInput,
  ComboboxOption,
  ComboboxOptions,
  Listbox,
  ListboxButton,
  ListboxOption,
  ListboxOptions,
} from '@headlessui/react';
import { Check, ChevronDown } from 'lucide-react';
import { useId, useState } from 'react';

interface Opcao<V extends string> {
  value: V;
  label: string;
  disabled?: boolean;
}

interface SelectProps<V extends string> {
  label: string;
  value: V;
  onChange(value: V): void;
  options: readonly Opcao<V>[];
  placeholder?: string;
  error?: string;
  disabled?: boolean;
  searchable?: boolean;
  required?: boolean;
}

const ancora = { to: 'bottom start', gap: '4px', padding: '8px' } as const;
const normalizar = (valor: string) =>
  valor
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase();

function ConteudoOpcao({ rotulo }: { rotulo: string }) {
  return (
    <>
      <span>{rotulo}</span>
      <Check size={16} className="select-check" aria-hidden="true" />
    </>
  );
}

export function Select<V extends string>({
  label,
  value,
  onChange,
  options,
  disabled = false,
  searchable = false,
  placeholder = 'Selecione',
  error,
  required = false,
}: SelectProps<V>) {
  const id = useId();
  const [busca, setBusca] = useState('');
  const obtido = options.find((opcao) => opcao.value === value);
  const buscaNormalizada = normalizar(busca.trim());
  const filtradas = options.filter((opcao) =>
    normalizar(opcao.label).includes(buscaNormalizada),
  );
  const acessibilidade = {
    id,
    'aria-labelledby': `${id}-label`,
    'aria-invalid': Boolean(error) || undefined,
    'aria-describedby': error ? `${id}-erro` : undefined,
  };

  return (
    <div className="campo campo-select">
      <label id={`${id}-label`} htmlFor={id}>
        {label}
      </label>
      {searchable ? (
        <Combobox
          value={value}
          disabled={disabled}
          onChange={(v) => {
            if (v !== null) onChange(v);
          }}
          onClose={() => setBusca('')}
        >
          <div className="select-buscavel">
            <ComboboxInput
              {...acessibilidade}
              className="select-campo"
              placeholder={placeholder}
              aria-required={required || undefined}
              displayValue={() => obtido?.label ?? ''}
              onChange={(e) => setBusca(e.target.value)}
            />
            <ComboboxButton
              className="select-abrir"
              aria-label={`Abrir opções de ${label.toLowerCase()}`}
            >
              <ChevronDown size={17} aria-hidden="true" />
            </ComboboxButton>
          </div>
          <ComboboxOptions
            anchor={ancora}
            modal={false}
            className="select-opcoes"
          >
            {filtradas.length ? (
              filtradas.map((opcao) => (
                <ComboboxOption
                  key={opcao.value}
                  value={opcao.value}
                  disabled={opcao.disabled}
                  className="select-opcao"
                >
                  <ConteudoOpcao rotulo={opcao.label} />
                </ComboboxOption>
              ))
            ) : (
              <div className="select-vazio" role="status">
                Nenhum resultado
              </div>
            )}
          </ComboboxOptions>
        </Combobox>
      ) : (
        <Listbox value={value} onChange={onChange} disabled={disabled}>
          <ListboxButton
            {...acessibilidade}
            className="select-campo select-lista"
            onKeyDownCapture={(e) => {
              if (e.key !== 'Enter') return;
              e.preventDefault();
              e.stopPropagation();
              e.currentTarget.click();
            }}
            data-placeholder={!obtido || undefined}
          >
            <span>{obtido?.label ?? placeholder}</span>
            <ChevronDown size={17} aria-hidden="true" />
          </ListboxButton>
          <ListboxOptions
            anchor={ancora}
            modal={false}
            className="select-opcoes"
          >
            {options.length ? (
              options.map((opcao) => (
                <ListboxOption
                  key={opcao.value}
                  value={opcao.value}
                  disabled={opcao.disabled}
                  className="select-opcao"
                >
                  <ConteudoOpcao rotulo={opcao.label} />
                </ListboxOption>
              ))
            ) : (
              <div className="select-vazio" role="status">
                Nenhum resultado
              </div>
            )}
          </ListboxOptions>
        </Listbox>
      )}
      {error && (
        <p id={`${id}-erro`} className="texto-perigo" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
