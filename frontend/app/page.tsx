import Link from 'next/link';
import { 
  Lightbulb, 
  Code, 
  BookOpen, 
  Zap,
  ArrowRight,
  CheckCircle,
  Users,
  Cpu
} from 'lucide-react';

export default function HomePage() {
  const features = [
    {
      icon: <Lightbulb className="h-8 w-8 text-primary-600" />,
      title: 'Project Analysis',
      description: 'Transform your project ideas into structured development plans with AI-powered analysis.',
    },
    {
      icon: <Code className="h-8 w-8 text-primary-600" />,
      title: 'Code Generation',
      description: 'Generate production-ready code in multiple programming languages and frameworks.',
    },
    {
      icon: <BookOpen className="h-8 w-8 text-primary-600" />,
      title: 'Learning Resources',
      description: 'Get personalized learning paths and documentation for your project.',
    },
    {
      icon: <Zap className="h-8 w-8 text-primary-600" />,
      title: 'Multi-Agent System',
      description: 'Specialized AI agents collaborate to provide comprehensive development assistance.',
    },
  ];

  const steps = [
    {
      number: '1',
      title: 'Describe Your Idea',
      description: 'Share your project idea or development challenge.',
    },
    {
      number: '2',
      title: 'AI Analysis',
      description: 'Our AI analyzes requirements and creates a development plan.',
    },
    {
      number: '3',
      title: 'Get Results',
      description: 'Receive code, documentation, and learning resources.',
    },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-b from-gray-50 to-white">
      {/* Hero Section */}
      <div className="relative overflow-hidden">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-24">
          <div className="text-center">
            <h1 className="text-5xl font-bold text-gray-900 sm:text-6xl">
              Super
              <span className="text-primary-600">DAD</span>
              <span className="block text-3xl mt-4 text-gray-600">
                AI Developer Assistant
              </span>
            </h1>
            <p className="mt-6 text-xl text-gray-600 max-w-3xl mx-auto">
              Transform your project ideas into complete development workflows with AI-powered assistance.
              From concept to code, Super_DAD helps you build better, faster.
            </p>
            <div className="mt-10 flex justify-center gap-4">
              <Link
                href="/projects/new"
                className="inline-flex items-center px-8 py-3 border border-transparent text-base font-medium rounded-md text-white bg-primary-600 hover:bg-primary-700 md:py-4 md:text-lg md:px-10"
              >
                Get Started
                <ArrowRight className="ml-2 h-5 w-5" />
              </Link>
              <Link
                href="/demo"
                className="inline-flex items-center px-8 py-3 border border-transparent text-base font-medium rounded-md text-primary-700 bg-primary-100 hover:bg-primary-200 md:py-4 md:text-lg md:px-10"
              >
                See Demo
              </Link>
            </div>
          </div>
        </div>
      </div>

      {/* Features */}
      <div className="py-12 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <h2 className="text-3xl font-bold text-gray-900 sm:text-4xl">
              How Super_DAD Works
            </h2>
            <p className="mt-4 text-xl text-gray-600 max-w-3xl mx-auto">
              Our multi-agent AI system works together to provide comprehensive development assistance
            </p>
          </div>

          <div className="mt-12 grid gap-8 md:grid-cols-2 lg:grid-cols-4">
            {features.map((feature, index) => (
              <div key={index} className="p-6 bg-white rounded-xl shadow-sm border border-gray-200">
                <div className="flex items-center justify-center h-12 w-12 rounded-md bg-primary-100 text-primary-600 mb-4">
                  {feature.icon}
                </div>
                <h3 className="text-lg font-semibold text-gray-900 mt-4">{feature.title}</h3>
                <p className="mt-2 text-gray-600">{feature.description}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* How It Works */}
      <div className="py-12 bg-gray-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center">
            <h2 className="text-3xl font-bold text-gray-900">How It Works</h2>
            <p className="mt-4 text-xl text-gray-600">
              Get from idea to implementation in three simple steps
            </p>
          </div>

          <div className="mt-10">
            <div className="grid gap-8 md:grid-cols-3">
              {steps.map((step, index) => (
                <div key={step.number} className="relative">
                  <div className="flex flex-col items-center text-center">
                    <div className="flex items-center justify-center h-12 w-12 rounded-full bg-primary-100 text-primary-600 text-xl font-bold">
                      {step.number}
                    </div>
                    <h3 className="mt-6 text-lg font-medium text-gray-900">{step.title}</h3>
                    <p className="mt-2 text-gray-600">{step.description}</p>
                  </div>
                  {index < steps.length - 1 && (
                    <div className="hidden md:block absolute top-6 left-3/4 w-1/4 h-0.5 bg-primary-200 -z-10" />
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* CTA Section */}
      <div className="bg-primary-700">
        <div className="max-w-7xl mx-auto py-12 px-4 sm:px-6 lg:py-16 lg:px-8 lg:flex lg:items-center lg:justify-between">
          <h2 className="text-3xl font-extrabold tracking-tight text-white sm:text-4xl">
            <span className="block">Ready to transform your development workflow?</span>
            <span className="block text-primary-200">Start building with Super_DAD today.</span>
          </h2>
          <div className="mt-8 flex lg:mt-0 lg:flex-shrink-0 lg:flex lg:items-center">
            <div className="inline-flex rounded-md shadow">
              <Link
                href="/signup"
                className="inline-flex items-center justify-center px-5 py-3 border border-transparent text-base font-medium rounded-md text-white bg-primary-600 hover:bg-primary-700"
              >
                Get Started
              </Link>
            </div>
            <div className="ml-3 inline-flex rounded-md shadow">
              <Link
                href="/demo"
                className="inline-flex items-center justify-center px-5 py-3 border border-transparent text-base font-medium rounded-md text-primary-600 bg-white hover:bg-gray-50"
              >
                Live Demo
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}