import { render, screen } from '@testing-library/react';
import HomePage from '../app/page';

// Mock next/link
jest.mock('next/link', () => {
  return ({ children, href }: { children: React.ReactNode; href: string }) => {
    return <a href={href}>{children}</a>;
  };
});

describe('HomePage', () => {
  it('renders the main heading', () => {
    render(<HomePage />);
    
    const heading = screen.getByText(/SuperDAD/i);
    expect(heading).toBeInTheDocument();
  });

  it('renders the subtitle', () => {
    render(<HomePage />);
    
    const subtitle = screen.getByText(/AI Developer Assistant/i);
    expect(subtitle).toBeInTheDocument();
  });

  it('renders the description', () => {
    render(<HomePage />);
    
    const description = screen.getByText(/Transform your project ideas/i);
    expect(description).toBeInTheDocument();
  });

  it('renders the Get Started button', () => {
    render(<HomePage />);
    
    const button = screen.getByRole('link', { name: /Get Started/i });
    expect(button).toBeInTheDocument();
    expect(button).toHaveAttribute('href', '/projects/new');
  });

  it('renders the See Demo button', () => {
    render(<HomePage />);
    
    const button = screen.getByRole('link', { name: /See Demo/i });
    expect(button).toBeInTheDocument();
    expect(button).toHaveAttribute('href', '/demo');
  });

  it('renders feature cards', () => {
    render(<HomePage />);
    
    const features = [
      'Project Analysis',
      'Code Generation',
      'Learning Resources',
      'Multi-Agent System',
    ];

    features.forEach(feature => {
      expect(screen.getByText(feature)).toBeInTheDocument();
    });
  });

  it('renders the how it works section', () => {
    render(<HomePage />);
    
    expect(screen.getByText('How It Works')).toBeInTheDocument();
    expect(screen.getByText('Describe Your Idea')).toBeInTheDocument();
    expect(screen.getByText('AI Analysis')).toBeInTheDocument();
    expect(screen.getByText('Get Results')).toBeInTheDocument();
  });
});