"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { TripFormData } from "@/types/trip";
import { MapPin, Plus, X } from "lucide-react";

interface DestinationStepProps {
	data: Partial<TripFormData>;
	onUpdate: (data: Partial<TripFormData>) => void;
	onNext: () => void;
}

export function DestinationStep({ data, onUpdate, onNext }: DestinationStepProps) {
	const [cities, setCities] = useState<string[]>(data.cities || []);
	const [currentCity, setCurrentCity] = useState("");

	useEffect(() => {
		onUpdate({ cities });
	}, [cities, onUpdate]);

	const addCity = () => {
		if (currentCity.trim() && !cities.includes(currentCity.trim())) {
			const newCities = [...cities, currentCity.trim()];
			setCities(newCities);
			setCurrentCity("");
		}
	};

	const removeCity = (cityToRemove: string) => {
		setCities(cities.filter(city => city !== cityToRemove));
	};

	const handleKeyPress = (e: React.KeyboardEvent) => {
		if (e.key === "Enter") {
			if (currentCity.trim()) {
				addCity();
			} else if (cities.length > 0) {
				onNext();
			}
		}
	};

	return (
		<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
			<div className="text-center mb-8">
				<motion.div
					initial={{ scale: 0 }}
					animate={{ scale: 1 }}
					transition={{ delay: 0.2, type: "spring", stiffness: 200 }}
					className="w-16 h-16 bg-gradient-to-br from-accent to-accent/80 rounded-full flex items-center justify-center mx-auto mb-4"
				>
					<MapPin className="w-8 h-8 text-accent-foreground" />
				</motion.div>
				<p className="text-muted-foreground">Which cities would you like to explore?</p>
			</div>

			<div className="space-y-4">
				<Label htmlFor="city" className="text-base font-medium">
					Add Destinations
				</Label>
				<div className="flex gap-2">
					<Input
						id="city"
						type="text"
						placeholder="e.g., Paris, Tokyo, Mumbai"
						value={currentCity}
						onChange={e => setCurrentCity(e.target.value)}
						onKeyPress={handleKeyPress}
						className="text-lg h-12 border-2 focus:border-primary transition-colors"
						autoFocus
					/>
					<Button
						onClick={addCity}
						disabled={!currentCity.trim()}
						className="h-12 px-6 bg-primary hover:bg-primary/90"
					>
						<Plus className="w-5 h-5" />
					</Button>
				</div>
			</div>

			<AnimatePresence>
				{cities.length > 0 && (
					<motion.div
						initial={{ opacity: 0, height: 0 }}
						animate={{ opacity: 1, height: "auto" }}
						exit={{ opacity: 0, height: 0 }}
						className="space-y-3"
					>
						<Label className="text-base font-medium">Your Destinations ({cities.length})</Label>
						<div className="flex flex-wrap gap-2">
							<AnimatePresence>
								{cities.map((city, index) => (
									<motion.div
										key={city}
										initial={{ opacity: 0, scale: 0.8 }}
										animate={{ opacity: 1, scale: 1 }}
										exit={{ opacity: 0, scale: 0.8 }}
										transition={{ delay: index * 0.1 }}
									>
										<Badge
											variant="secondary"
											className="text-sm py-2 px-4 bg-primary/10 text-primary border-primary/20"
										>
											{city}
											<button
												onClick={() => removeCity(city)}
												className="ml-2 hover:text-red-600 transition-colors"
											>
												<X className="w-3 h-3" />
											</button>
										</Badge>
									</motion.div>
								))}
							</AnimatePresence>
						</div>
					</motion.div>
				)}
			</AnimatePresence>

			<div className="text-center text-sm text-muted-foreground">
				{cities.length === 0 ? "Add at least one destination to continue" : "Press Enter or click Next to continue"}
			</div>
		</motion.div>
	);
}
