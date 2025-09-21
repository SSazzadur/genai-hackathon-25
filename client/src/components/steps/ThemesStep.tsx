"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { TripFormData, TRAVEL_THEMES } from "@/types/trip";
import { Heart, Camera, Waves, ShoppingBag, Music, Mountain, Compass, Church, TreePine } from "lucide-react";

const THEME_ICONS = {
	heritage: Church,
	food: Heart,
	adventure: Mountain,
	nature: TreePine,
	culture: Compass,
	beach: Waves,
	shopping: ShoppingBag,
	nightlife: Music,
	spiritual: Church,
	wildlife: TreePine,
} as const;

interface ThemesStepProps {
	data: Partial<TripFormData>;
	onUpdate: (data: Partial<TripFormData>) => void;
	onNext: () => void;
}

export function ThemesStep({ data, onUpdate, onNext }: ThemesStepProps) {
	const [selectedThemes, setSelectedThemes] = useState<string[]>(data.themes || []);

	useEffect(() => {
		onUpdate({ themes: selectedThemes });
	}, [selectedThemes, onUpdate]);

	const toggleTheme = (theme: string) => {
		setSelectedThemes(prev => (prev.includes(theme) ? prev.filter(t => t !== theme) : [...prev, theme]));
	};

	const handleKeyPress = (e: React.KeyboardEvent) => {
		if (e.key === "Enter" && selectedThemes.length > 0) {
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
					className="w-16 h-16 bg-gradient-to-br from-chart-4 to-chart-4/80 rounded-full flex items-center justify-center mx-auto mb-4"
				>
					<Heart className="w-8 h-8 text-primary-foreground" />
				</motion.div>
				<p className="text-muted-foreground">What interests you most during travel?</p>
			</div>

			<div className="space-y-4">
				<Label className="text-base font-medium">Select Your Interests ({selectedThemes.length} selected)</Label>

				<div className="grid grid-cols-2 gap-3">
					<AnimatePresence>
						{TRAVEL_THEMES.map((theme, index) => {
							const IconComponent = THEME_ICONS[theme] || Camera;
							const isSelected = selectedThemes.includes(theme);

							return (
								<motion.div
									key={theme}
									initial={{ opacity: 0, scale: 0.8 }}
									animate={{ opacity: 1, scale: 1 }}
									transition={{ delay: index * 0.1 }}
								>
									<Button
										variant={isSelected ? "default" : "outline"}
										onClick={() => toggleTheme(theme)}
										className={`
                      w-full h-16 flex flex-col items-center justify-center gap-1 transition-all duration-200
                      ${
							isSelected
								? "bg-primary hover:bg-primary/90 text-primary-foreground shadow-lg scale-102"
								: "hover:bg-muted hover:border-primary hover:scale-102"
						}
                    `}
									>
										<IconComponent className="w-5 h-5" />
										<span className="text-sm capitalize font-medium">{theme}</span>
									</Button>
								</motion.div>
							);
						})}
					</AnimatePresence>
				</div>

				{selectedThemes.length > 0 && (
					<motion.div
						initial={{ opacity: 0, y: 10 }}
						animate={{ opacity: 1, y: 0 }}
						className="bg-gradient-to-r from-muted to-muted/50 p-4 rounded-lg"
					>
						<p className="text-center text-foreground">
							Selected interests: <span className="font-semibold">{selectedThemes.join(", ")}</span>
						</p>
					</motion.div>
				)}
			</div>

			<div className="text-center text-sm text-muted-foreground">
				{selectedThemes.length === 0 ? "Please select at least one interest" : "Press Enter to continue"}
			</div>
		</motion.div>
	);
}
