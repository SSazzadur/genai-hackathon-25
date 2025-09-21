"use client";

import { useState, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Button } from "@/components/ui/button";
import { ChevronLeft } from "lucide-react";
import Image from "next/image";

import { TripFormData, TripPlanResult } from "@/types/trip";
import { NameStep } from "./steps/NameStep";
import { OriginStep } from "./steps/OriginStep";
import { DestinationStep } from "./steps/DestinationStep";
import { DateStep } from "./steps/DateStep";
import { BudgetStep } from "./steps/BudgetStep";
import { ThemesStep } from "./steps/ThemesStep";
import { PaceStep } from "./steps/PaceStep";
import { ProgressTracker } from "./ProgressTracker";
import { TripResults } from "./TripResults";

const FORM_STEPS = [
	{ id: "name", title: "Welcome", component: NameStep },
	{ id: "origin", title: "Origin", component: OriginStep },
	{ id: "destination", title: "Destination", component: DestinationStep },
	{ id: "dates", title: "Travel Dates", component: DateStep },
	{ id: "budget", title: "Budget", component: BudgetStep },
	{ id: "themes", title: "Interests", component: ThemesStep },
	{ id: "pace", title: "Travel Style", component: PaceStep },
];

type FormState = "form" | "processing" | "results";

export function TripPlannerForm() {
	const [currentStep, setCurrentStep] = useState(0);
	const [formState, setFormState] = useState<FormState>("form");
	const [formData, setFormData] = useState<TripFormData>({
		traveler_name: "",
		origin_city: "",
		cities: [],
		start_date: "",
		end_date: "",
		budget_total: 0,
		currency: "INR",
		themes: [],
		pace: "balanced",
		language: "en",
	});
	const [tripResult, setTripResult] = useState<TripPlanResult | null>(null);

	const updateFormData = useCallback((updates: Partial<TripFormData>) => {
		setFormData(prev => ({ ...prev, ...updates }));
	}, []);

	const canProceed = () => {
		const step = FORM_STEPS[currentStep];
		switch (step.id) {
			case "name":
				return formData.traveler_name.trim().length > 0;
			case "origin":
				return formData.origin_city.trim().length > 0;
			case "destination":
				return formData.cities.length > 0;
			case "dates":
				return formData.start_date && formData.end_date;
			case "budget":
				return formData.budget_total > 0 && formData.currency;
			case "themes":
				return formData.themes.length > 0;
			case "pace":
				return formData.pace;
			default:
				return false;
		}
	};

	const handleNext = () => {
		if (currentStep < FORM_STEPS.length - 1) {
			setCurrentStep(prev => prev + 1);
		}
	};

	const handlePrevious = () => {
		if (currentStep > 0) {
			setCurrentStep(prev => prev - 1);
		}
	};

	const handleSubmit = () => {
		setFormState("processing");
	};

	const handlePlanningComplete = (result: TripPlanResult) => {
		setTripResult(result);
		setFormState("results");
	};

	const handleNewTrip = () => {
		setCurrentStep(0);
		setFormState("form");
		setFormData({
			traveler_name: "",
			origin_city: "",
			cities: [],
			start_date: "",
			end_date: "",
			budget_total: 0,
			currency: "INR",
			themes: [],
			pace: "balanced",
			language: "en",
		});
		setTripResult(null);
	};

	// Show processing state
	if (formState === "processing") {
		return (
			<ProgressTracker
				formData={formData}
				onComplete={handlePlanningComplete}
				isVisible={true}
				onError={error => {
					console.error("Trip planning failed:", error);
					setFormState("form");
				}}
			/>
		);
	}

	// Show results state
	if (formState === "results" && tripResult) {
		return <TripResults result={tripResult} onNewTrip={handleNewTrip} />;
	}

	const progress = ((currentStep + 1) / FORM_STEPS.length) * 100;
	const CurrentStepComponent = FORM_STEPS[currentStep].component;

	return (
		<div className="min-h-screen bg-gradient-to-br from-background to-muted flex items-center justify-center p-4">
			<Card className="w-full max-w-2xl">
				<CardContent className="p-8">
					{/* Header */}
					<div className="text-center mb-8">
						<motion.div
							className="flex items-center justify-center gap-3 mb-2"
							initial={{ opacity: 0, y: -20 }}
							animate={{ opacity: 1, y: 0 }}
						>
							<Image src="/wanderlust-icon.svg" alt="Wanderlust AI" width={40} height={40} className="w-10 h-10" />
							<h1 className="text-3xl font-bold bg-gradient-to-r from-primary to-primary/70 bg-clip-text text-transparent">
								Wanderlust AI
							</h1>
						</motion.div>
						<motion.p
							className="text-muted-foreground"
							initial={{ opacity: 0 }}
							animate={{ opacity: 1 }}
							transition={{ delay: 0.1 }}
						>
							Let AI create your perfect travel adventure
						</motion.p>
					</div>

					{/* Progress Bar */}
					<div className="mb-8">
						<div className="flex justify-between text-sm text-muted-foreground mb-2">
							<span>
								Step {currentStep + 1} of {FORM_STEPS.length}
							</span>
							<span>{Math.round(progress)}% complete</span>
						</div>
						<Progress value={progress} className="h-2" />
						<div className="mt-2 text-sm font-medium text-primary">{FORM_STEPS[currentStep].title}</div>
					</div>

					{/* Form Step */}
					<AnimatePresence mode="wait">
						<motion.div
							key={currentStep}
							initial={{ opacity: 0, x: 20 }}
							animate={{ opacity: 1, x: 0 }}
							exit={{ opacity: 0, x: -20 }}
							transition={{ duration: 0.3 }}
							className="mb-8"
						>
							<CurrentStepComponent data={formData} onUpdate={updateFormData} onNext={handleNext} />
						</motion.div>
					</AnimatePresence>

					{/* Navigation */}
					<div className="flex justify-between">
						<Button
							variant="outline"
							onClick={handlePrevious}
							disabled={currentStep === 0}
							className="flex items-center gap-2"
						>
							<ChevronLeft className="w-4 h-4" />
							Previous
						</Button>

						{currentStep === FORM_STEPS.length - 1 ? (
							<Button onClick={handleSubmit} disabled={!canProceed()} className="bg-primary hover:bg-primary/90">
								Create My Trip
							</Button>
						) : (
							<Button onClick={handleNext} disabled={!canProceed()} className="bg-primary hover:bg-primary/90">
								Continue
							</Button>
						)}
					</div>
				</CardContent>
			</Card>
		</div>
	);
}
