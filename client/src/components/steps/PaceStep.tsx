"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { TripFormData } from "@/types/trip";
import { Clock, Zap, Coffee } from "lucide-react";

const PACE_OPTIONS = [
	{
		value: "slow" as const,
		label: "Relaxed",
		description: "Take it easy, plenty of time to explore",
		icon: Coffee,
		color: "from-primary to-primary/80",
	},
	{
		value: "balanced" as const,
		label: "Balanced",
		description: "Good mix of activities and rest time",
		icon: Clock,
		color: "from-primary to-primary/80",
	},
	{
		value: "fast" as const,
		label: "Packed",
		description: "See as much as possible in limited time",
		icon: Zap,
		color: "from-primary to-primary/80",
	},
];

interface PaceStepProps {
	data: Partial<TripFormData>;
	onUpdate: (data: Partial<TripFormData>) => void;
	onNext: () => void;
}

export function PaceStep({ data, onUpdate, onNext }: PaceStepProps) {
	const [selectedPace, setSelectedPace] = useState<"slow" | "balanced" | "fast">(data.pace || "balanced");

	useEffect(() => {
		onUpdate({ pace: selectedPace });
	}, [selectedPace, onUpdate]);

	const handlePaceSelect = (pace: "slow" | "balanced" | "fast") => {
		setSelectedPace(pace);
		// Auto advance after selection
		// setTimeout(() => {
		// 	onNext();
		// }, 800);
	};

	const handleKeyPress = (e: React.KeyboardEvent) => {
		if (e.key === "Enter") {
			onNext();
		}
	};

	return (
		<motion.div
			initial={{ opacity: 0, y: 20 }}
			animate={{ opacity: 1, y: 0 }}
			className="space-y-6"
			onKeyDown={handleKeyPress}
		>
			<div className="text-center mb-8">
				<motion.div
					initial={{ scale: 0 }}
					animate={{ scale: 1 }}
					transition={{ delay: 0.2, type: "spring", stiffness: 200 }}
					className="w-16 h-16 bg-gradient-to-br from-accent to-accent/80 rounded-full flex items-center justify-center mx-auto mb-4"
				>
					<Clock className="w-8 h-8 text-accent-foreground" />
				</motion.div>
				<p className="text-muted-foreground">What&apos;s your preferred travel pace?</p>
			</div>

			<div className="space-y-4">
				<Label className="text-base font-medium">Choose Your Travel Style</Label>

				<div className="space-y-4">
					{PACE_OPTIONS.map((option, index) => {
						const IconComponent = option.icon;
						const isSelected = selectedPace === option.value;

						return (
							<motion.div
								key={option.value}
								initial={{ opacity: 0, x: -20 }}
								animate={{ opacity: 1, x: 0 }}
								transition={{ delay: index * 0.1 }}
							>
								<Button
									variant="outline"
									onClick={() => handlePaceSelect(option.value)}
									className={`
                    w-full h-20 p-4 flex items-center gap-4 text-left transition-all duration-300
                    ${
						isSelected
							? `bg-gradient-to-r ${option.color} text-white border-transparent shadow-lg scale-105`
							: "hover:bg-gray-50 hover:border-gray-300 hover:scale-102"
					}
                  `}
								>
									<div
										className={`
                    w-12 h-12 rounded-full flex items-center justify-center
                    ${isSelected ? "bg-white/20" : "bg-gray-100"}
                  `}
									>
										<IconComponent
											className={`w-6 h-6 ${isSelected ? "text-white" : "text-muted-foreground"}`}
										/>
									</div>
									<div className="flex-1">
										<h3 className={`font-semibold text-lg ${isSelected ? "text-white" : "text-gray-800"}`}>
											{option.label}
										</h3>
										<p className={`text-sm ${isSelected ? "text-white/80" : "text-muted-foreground"}`}>
											{option.description}
										</p>
									</div>
									{isSelected && (
										<motion.div
											initial={{ scale: 0 }}
											animate={{ scale: 1 }}
											className="w-6 h-6 bg-white rounded-full flex items-center justify-center"
										>
											<div className="w-3 h-3 bg-green-500 rounded-full" />
										</motion.div>
									)}
								</Button>
							</motion.div>
						);
					})}
				</div>
			</div>

			<div className="text-center text-sm text-muted-foreground">Select your preferred pace to continue</div>
		</motion.div>
	);
}
