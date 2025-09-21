"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { TripFormData } from "@/types/trip";
import { MapPin } from "lucide-react";

interface OriginStepProps {
	data: Partial<TripFormData>;
	onUpdate: (data: Partial<TripFormData>) => void;
	onNext: () => void;
}

export function OriginStep({ data, onUpdate, onNext }: OriginStepProps) {
	const [origin, setOrigin] = useState(data.origin_city || "");

	useEffect(() => {
		onUpdate({ origin_city: origin });
	}, [origin, onUpdate]);

	const handleKeyPress = (e: React.KeyboardEvent) => {
		if (e.key === "Enter" && origin.trim()) {
			onNext();
		}
	};

	return (
		<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
			<div className="text-center mb-8">
				<motion.div
					initial={{ scale: 0 }}
					animate={{ scale: 1 }}
					transition={{ delay: 0.2, type: "spring", stiffness: 200 }}
					className="w-16 h-16 bg-gradient-to-br from-secondary to-secondary/80 rounded-full flex items-center justify-center mx-auto mb-4"
				>
					<MapPin className="w-8 h-8" />
				</motion.div>
				<p className="text-muted-foreground">Where will your adventure begin?</p>
			</div>

			<div className="space-y-4">
				<Label htmlFor="origin" className="text-base font-medium">
					Starting City
				</Label>
				<Input
					id="origin"
					type="text"
					placeholder="e.g., New York, Mumbai, London"
					value={origin}
					onChange={e => setOrigin(e.target.value)}
					onKeyPress={handleKeyPress}
					className="text-lg h-12 border-2 focus:border-primary transition-colors"
					autoFocus
				/>
			</div>

			<div className="text-center text-sm text-muted-foreground">Press Enter to continue</div>
		</motion.div>
	);
}
