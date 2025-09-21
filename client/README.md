# Wanderlust AI - Personalized Trip Planner

<p align="center">
  <img src="./public/wanderlust-icon.svg" alt="Wanderlust AI" width="64" height="64">
</p>

A beautiful, AI-powered trip planning application built with Next.js that creates personalized travel itineraries through an intuitive multi-step form experience.

## 🌟 Features

-   **Multi-Step Form**: 7-step guided form with smooth animations and validation
-   **AI Integration**: Real-time streaming API connection with progress tracking
-   **Beautiful UI**: Built with shadcn/ui components and Tailwind CSS
-   **Responsive Design**: Mobile-first approach with consistent design system
-   **Real-time Progress**: Live updates during AI trip planning process
-   **Comprehensive Results**: Detailed trip display with accommodations, cuisine, insights, and more
-   **Custom Branding**: Beautiful SVG logo and consistent visual identity
-   **Smooth Animations**: Framer Motion animations throughout the experience

## 🎯 Form Steps

1. **Name**: Collect traveler's name with personalized welcome
2. **Origin**: Starting city selection with search functionality
3. **Destinations**: Multiple destination cities with badge management
4. **Dates**: Calendar-based date range selection with validation
5. **Budget**: Budget amount with multi-currency support
6. **Themes**: Travel interests selection (heritage, food, adventure, nature, etc.)
7. **Pace**: Travel pace preference (relaxed, balanced, packed)

## 🚀 Getting Started

### Prerequisites

-   Node.js 18+
-   npm, yarn, or pnpm

### Installation

1. Clone the repository
2. Install dependencies:
    ```bash
    npm install
    ```
3. Run the development server:
    ```bash
    npm run dev
    ```
4. Open [http://localhost:3000](http://localhost:3000) in your browser

## 🛠️ Tech Stack

-   **Framework**: Next.js 15 with App Router
-   **Language**: TypeScript
-   **Styling**: Tailwind CSS v4
-   **UI Components**: shadcn/ui
-   **Animations**: Framer Motion
-   **Icons**: Lucide React + Custom SVG logo
-   **API Integration**: Streaming fetch with EventSource parsing
-   **Date Handling**: date-fns
-   **Form Validation**: Built-in TypeScript validation

## 🎨 Design System

The application uses a cohesive design system with:

-   **Custom Brand Identity**: "Wanderlust AI" with custom SVG logo
-   **shadcn Color System**: Consistent theming across all components
-   **Responsive Grid**: Mobile-first 3-column layout system
-   **Typography Hierarchy**: Clear visual hierarchy for all content
-   **Icon System**: Lucide React icons with consistent sizing

## 🤖 AI Integration

-   **Streaming API**: Real-time connection to hackaton-ai-agent.onrender.com
-   **Progress Tracking**: Live updates during trip planning process
-   **EventStream Parsing**: Proper SSE format handling with fallback
-   **Comprehensive Results**: All trip data displayed in organized sections

## 📊 Trip Results Display

The comprehensive results page includes:

-   **Overview**: Trip summary with key details
-   **Accommodations**: Hotel and lodging recommendations
-   **Budget Breakdown**: Detailed cost analysis
-   **Local Cuisine**: Food and restaurant suggestions
-   **Travel Tips**: Practical advice and recommendations
-   **Insights**: AI-powered travel insights
-   **Emergency Info**: Important emergency contacts and information

## 📱 Responsive Design

-   **Mobile-first approach**: Optimized for all screen sizes
-   **Touch-friendly interactions**: Large buttons and accessible controls
-   **Adaptive layouts**: Content adjusts gracefully across devices
-   **Performance optimized**: Fast loading with Next.js Image optimization

## 🔧 Key Components

-   **TripPlannerForm**: Main form container with step management and branding
-   **Step Components**: Individual step implementations (NameStep, OriginStep, etc.)
-   **ProgressTracker**: Real-time AI planning progress with streaming updates
-   **TripResults**: Comprehensive results display with all trip data sections
-   **Brand Assets**: Custom SVG logo and favicon with consistent theming

## 🐛 Issues Fixed

-   ✅ **Maximum update depth exceeded**: Fixed with `useCallback` implementation
-   ✅ **Color consistency**: Migrated to shadcn theme colors only
-   ✅ **EventStream parsing**: Fixed SSE "data:" prefix handling
-   ✅ **Progress visibility**: Resolved streaming progress display issues
-   ✅ **Form validation**: Added comprehensive validation for all steps
-   ✅ **Animation performance**: Optimized to prevent unnecessary re-renders

## 🎯 Current Status

✅ **Completed Features:**

-   Multi-step form with validation and animations
-   API integration with streaming progress tracking
-   Comprehensive results display showing all trip data
-   Custom branding with "Wanderlust AI" identity
-   Responsive design with mobile optimization
-   Real-time progress updates during AI processing

## 🚧 Production Readiness

**Ready for Production:**

-   Complete end-to-end trip planning flow
-   Error handling and loading states
-   Responsive design across all devices
-   Comprehensive data display
-   Custom branding and visual identity

**Optional Enhancements:**

-   Data persistence with local storage
-   User authentication system
-   Trip saving and sharing functionality
-   Enhanced error recovery mechanisms

---

<p align="center">
  Built with ❤️ using Next.js, shadcn/ui, and AI
  <br>
  <strong>Wanderlust AI - Your Personalized Travel Companion</strong>
</p>
