"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { TripFormData } from "@/types/trip";
import { User } from "lucide-react";

interface NameStepProps {
	data: Partial<TripFormData>;
	onUpdate: (data: Partial<TripFormData>) => void;
	onNext: () => void;
}

export function NameStep({ data, onUpdate, onNext }: NameStepProps) {
	const [name, setName] = useState(data.traveler_name || "");

	useEffect(() => {
		onUpdate({ traveler_name: name });
	}, [name, onUpdate]);

	const handleKeyPress = (e: React.KeyboardEvent) => {
		if (e.key === "Enter" && name.trim()) {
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
					className="w-16 h-16 bg-gradient-to-br from-primary to-primary/80 rounded-full flex items-center justify-center mx-auto mb-4"
				>
					<User className="w-8 h-8 text-white" />
				</motion.div>
						<p className="text-muted-foreground">
			Let&apos;s start by getting to know you! What should we call you?
		</p>
			</div>

			<div className="space-y-4">
				<Label htmlFor="name" className="text-base font-medium">
					Your Name
				</Label>
				<Input
					id="name"
					type="text"
					placeholder="Enter your name"
					value={name}
					onChange={e => setName(e.target.value)}
					onKeyPress={handleKeyPress}
					className="text-lg h-12 border-2 focus:border-primary transition-colors"
					autoFocus
				/>
			</div>

					<div className="text-center text-sm text-muted-foreground">
			Press Enter to continue
		</div>
		</motion.div>
	);
}
