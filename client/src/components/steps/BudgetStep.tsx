"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { TripFormData, CURRENCIES } from "@/types/trip";
import { Wallet } from "lucide-react";

interface BudgetStepProps {
	data: Partial<TripFormData>;
	onUpdate: (data: Partial<TripFormData>) => void;
	onNext: () => void;
}

export function BudgetStep({ data, onUpdate, onNext }: BudgetStepProps) {
	const [budget, setBudget] = useState<string>(data.budget_total?.toString() || "");
	const [currency, setCurrency] = useState<string>(data.currency || "INR");

	useEffect(() => {
		onUpdate({
			budget_total: budget ? parseFloat(budget) : 0,
			currency,
		});
	}, [budget, currency, onUpdate]);

	const handleKeyPress = (e: React.KeyboardEvent) => {
		if (e.key === "Enter" && budget && parseFloat(budget) > 0) {
			onNext();
		}
	};

	const selectedCurrency = CURRENCIES.find(c => c.code === currency);

	return (
		<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
			<div className="text-center mb-8">
				<motion.div
					initial={{ scale: 0 }}
					animate={{ scale: 1 }}
					transition={{ delay: 0.2, type: "spring", stiffness: 200 }}
					className="w-16 h-16 bg-gradient-to-br from-chart-2 to-chart-2/80 rounded-full flex items-center justify-center mx-auto mb-4"
				>
					<Wallet className="w-8 h-8 text-primary-foreground" />
				</motion.div>
				<p className="text-muted-foreground">What&apos;s your budget for this trip?</p>
			</div>

			<div className="space-y-6">
				<div className="space-y-3">
					<Label htmlFor="currency" className="text-base font-medium">
						Currency
					</Label>
					<Select value={currency} onValueChange={setCurrency}>
						<SelectTrigger className="h-12 border-2 focus:border-primary">
							<SelectValue placeholder="Select currency" />
						</SelectTrigger>
						<SelectContent>
							{CURRENCIES.map(curr => (
								<SelectItem key={curr.code} value={curr.code}>
									<div className="flex items-center gap-2">
										<span className="font-medium">{curr.symbol}</span>
										<span>
											{curr.name} ({curr.code})
										</span>
									</div>
								</SelectItem>
							))}
						</SelectContent>
					</Select>
				</div>

				<div className="space-y-3">
					<Label htmlFor="budget" className="text-base font-medium">
						Total Budget
					</Label>
					<div className="relative">
						<span className="absolute left-3 top-1/2 transform -translate-y-1/2 text-muted-foreground font-medium text-lg">
							{selectedCurrency?.symbol}
						</span>
						<Input
							id="budget"
							type="number"
							placeholder="Enter your total budget"
							value={budget === "0" ? "" : budget}
							onChange={e => setBudget(e.target.value)}
							onKeyPress={handleKeyPress}
							className="text-lg h-12 pl-8 border-2 focus:border-primary transition-colors"
							min="1"
							autoFocus
						/>
					</div>
				</div>

				{budget && parseFloat(budget) > 0 && (
					<motion.div
						initial={{ opacity: 0, y: 10 }}
						animate={{ opacity: 1, y: 0 }}
						className="bg-gradient-to-r from-muted to-muted/50 p-4 rounded-lg"
					>
						<p className="text-center text-foreground">
							Budget:{" "}
							<span className="font-semibold">
								{selectedCurrency?.symbol}
								{parseFloat(budget).toLocaleString()}
							</span>
						</p>
					</motion.div>
				)}
			</div>

			<div className="text-center text-sm text-muted-foreground">
				{!budget || parseFloat(budget) <= 0 ? "Please enter a valid budget amount" : "Press Enter to continue"}
			</div>
		</motion.div>
	);
}
