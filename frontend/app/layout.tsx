import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import { ToastContainer } from 'react-toastify';
import 'react-toastify/dist/ReactToastify.css';
import { Providers } from '@/lib/providers';

const inter = Inter({ subsets: ['latin'] });

export const metadata: Metadata = {
  title: 'Super_DAD - AI Developer Assistant',
  description: 'Transform project ideas into structured learning and development workflows',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full">
      <body className={`${inter.className} h-full bg-gray-50`}>
        <Providers>
          <div className="min-h-screen flex flex-col">
            <header className="bg-white shadow-sm border-b">
              <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                <div className="flex justify-between items-center h-16">
                  <div className="flex items-center">
                    <div className="flex-shrink-0">
                      <h1 className="text-2xl font-bold text-primary-600">
                        Super_DAD
                      </h1>
                    </div>
                    <nav className="ml-10 flex space-x-8">
                      <a
                        href="/"
                        className="text-gray-700 hover:text-primary-600 px-3 py-2 text-sm font-medium"
                      >
                        Home
                      </a>
                      <a
                        href="/projects"
                        className="text-gray-700 hover:text-primary-600 px-3 py-2 text-sm font-medium"
                      >
                        Projects
                      </a>
                      <a
                        href="/workflows"
                        className="text-gray-700 hover:text-primary-600 px-3 py-2 text-sm font-medium"
                      >
                        Workflows
                      </a>
                      <a
                        href="/documentation"
                        className="text-gray-700 hover:text-primary-600 px-3 py-2 text-sm font-medium"
                      >
                        Documentation
                      </a>
                    </nav>
                  </div>
                  <div className="flex items-center space-x-4">
                    <button className="text-gray-700 hover:text-primary-600 px-3 py-2 text-sm font-medium">
                      Sign In
                    </button>
                    <button className="bg-primary-600 text-white px-4 py-2 rounded-md text-sm font-medium hover:bg-primary-700">
                      Get Started
                    </button>
                  </div>
                </div>
              </div>
            </header>
            <main className="flex-grow">{children}</main>
            <footer className="bg-white border-t">
              <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
                <div className="flex justify-between items-center">
                  <div>
                    <p className="text-gray-600 text-sm">
                      © 2024 Super_DAD. All rights reserved.
                    </p>
                  </div>
                  <div className="flex space-x-6">
                    <a
                      href="/privacy"
                      className="text-gray-600 hover:text-primary-600 text-sm"
                    >
                      Privacy Policy
                    </a>
                    <a
                      href="/terms"
                      className="text-gray-600 hover:text-primary-600 text-sm"
                    >
                      Terms of Service
                    </a>
                    <a
                      href="/contact"
                      className="text-gray-600 hover:text-primary-600 text-sm"
                    >
                      Contact
                    </a>
                  </div>
                </div>
              </div>
            </footer>
          </div>
          <ToastContainer
            position="bottom-right"
            autoClose={5000}
            hideProgressBar={false}
            newestOnTop
            closeOnClick
            rtl={false}
            pauseOnFocusLoss
            draggable
            pauseOnHover
          />
        </Providers>
      </body>
    </html>
  );
}