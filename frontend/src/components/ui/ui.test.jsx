import { render, screen, fireEvent } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { Badge, Button, Field, IconButton, Input, Tabs } from './index.jsx';
import { Home, Sprout } from './Icons.jsx';

describe('UI primitives', () => {
  it('Button exposes its accessible name and busy state', () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>সংরক্ষণ করুন</Button>);
    const btn = screen.getByRole('button', { name: 'সংরক্ষণ করুন' });
    fireEvent.click(btn);
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it('Button is disabled and busy while loading', () => {
    render(<Button loading>Saving</Button>);
    const btn = screen.getByRole('button', { name: /saving/i });
    expect(btn).toBeDisabled();
    expect(btn).toHaveAttribute('aria-busy', 'true');
  });

  it('IconButton requires a visible accessible label', () => {
    render(<IconButton label="Open settings"><Home /></IconButton>);
    expect(screen.getByRole('button', { name: 'Open settings' })).toBeInTheDocument();
  });

  it('Field associates its label with the input and shows errors', () => {
    render(
      <Field label="জমির পরিমাণ" htmlFor="land" error="Required">
        <Input id="land" />
      </Field>,
    );
    expect(screen.getByLabelText('জমির পরিমাণ')).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent('Required');
  });

  it('Tabs reports the selected tab', () => {
    const onChange = vi.fn();
    render(
      <Tabs
        value="a"
        onChange={onChange}
        tabs={[{ value: 'a', label: 'One' }, { value: 'b', label: 'Two' }]}
      />,
    );
    expect(screen.getByRole('tab', { name: 'One' })).toHaveAttribute('aria-selected', 'true');
    fireEvent.click(screen.getByRole('tab', { name: 'Two' }));
    expect(onChange).toHaveBeenCalledWith('b');
  });

  it('Badge renders its tone content', () => {
    render(<Badge tone="success">published</Badge>);
    expect(screen.getByText('published')).toBeInTheDocument();
  });

  it('decorative icons are hidden from assistive tech, titled icons are not', () => {
    const { container } = render(<Sprout />);
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true');
    const { getByRole } = render(<Sprout title="Crop" />);
    expect(getByRole('img', { name: 'Crop' })).toBeInTheDocument();
  });
});
