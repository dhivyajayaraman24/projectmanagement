import { render, screen } from '@testing-library/react';

import App from './App.jsx';

// feature_id=FEAT-000 run_id=4a7df2c6e05548c591230722f01b26f2
// task_id=TASK-001 ac_id=AC-001 verifies the preview shell renders.
test('renders the to-do list tracker shell', () => {
  render(<App />);

  expect(
    screen.getByRole('heading', {
      level: 1,
      name: 'To-Do List Tracker',
    }),
  ).toBeInTheDocument();
  expect(screen.getByText(/application shell is online/i)).toBeInTheDocument();
});
